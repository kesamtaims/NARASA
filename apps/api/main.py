"""NARASA API (FastAPI). Jalankan: uvicorn apps.api.main:app --reload"""
import csv
import io
import re
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Header, HTTPException, Query, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from services.agent.audit import AuditLog
from services.agent.llm import LLM
from services.agent.memory import SessionStore
from services.agent.orchestrator import Orchestrator
from services.planner.roadmap import build_roadmap
from services.planner.study_planner import generate_study_plan
from services.quiz.generator import LLMRequired, QuizFailed, QuizService
from services.rag.ingest import SUPPORTED, doc_id, ingest_directory, ingest_file, save_processed
from services.rag.retriever import Retriever
from services.settings import AUDIT_FILE, PROCESSED_DIR, RAW_DIR, WEB_DIR
from services.tools import build_registry
from services.verifier.verifier import Verifier

ROLES = {"mahasiswa", "dosen", "admin"}


class ChatIn(BaseModel):
    session_id: str | None = None
    doc: str | None = None  # file materi yang sedang aktif (kosong = semua materi)
    message: str = Field(min_length=1, max_length=2000)


class SummaryIn(BaseModel):
    query: str = Field(default="file ini", min_length=1)
    doc: str | None = None


class PlanIn(BaseModel):
    topics: list[str] = Field(min_length=1)
    days: int = Field(default=5, ge=1, le=30)
    minutes_per_day: int = Field(default=60, ge=15, le=240)


class RoadmapIn(BaseModel):
    goal: str = Field(min_length=3)
    level: str = "pemula"


class QuizIn(BaseModel):
    topic: str = "all"
    doc: str | None = None
    level: str = "sedang"
    count: int = Field(default=5, ge=1, le=10)


class FeedbackIn(BaseModel):
    rating: Literal["up", "down"]
    session_id: str | None = None
    excerpt: str = Field(default="", max_length=200)


class AnswerIn(BaseModel):
    answers: list[int | None]


def create_app(llm=None) -> FastAPI:
    llm = llm or LLM()
    audit = AuditLog(AUDIT_FILE)
    chunks = ingest_directory(RAW_DIR)
    save_processed(chunks, PROCESSED_DIR)
    retriever = Retriever(chunks)
    tools = build_registry()
    orch = Orchestrator(retriever, llm, Verifier(llm), audit, SessionStore(), tools)
    quizzes = QuizService(retriever, llm)
    feedback = {"up": 0, "down": 0}
    attempts: list[dict] = []  # quiz_attempts (Bab 5.3), disimpan di memori pada prototipe

    app = FastAPI(title="NARASA API", version="0.1.0")

    def owner_of(x_owner: str) -> str:
        return re.sub(r"[^A-Za-z0-9_-]", "", x_owner)[:24] or "anon"

    def role_of(x_role: str) -> str:
        r = x_role.lower()
        if r not in ROLES:
            raise HTTPException(400, "Role tidak dikenal")
        return r

    @app.get("/api/v1/health")
    def health():
        return {"status": "ok", "llm": llm.available, "chunks": len(retriever.chunks)}

    @app.get("/api/v1/topics")
    def topics(x_owner: str = Header(default="")):
        return {"topics": retriever.topics(owner_of(x_owner))}

    @app.post("/api/v1/chat")
    def chat(body: ChatIn, x_role: str = Header(default="mahasiswa"), x_owner: str = Header(default="")):
        return orch.handle(body.session_id, body.message, role_of(x_role), owner_of(x_owner), body.doc)

    @app.post("/api/v1/documents")
    async def documents(file: UploadFile = File(...), x_role: str = Header(default="mahasiswa"),
                        x_owner: str = Header(default="")):
        role, owner = role_of(x_role), owner_of(x_owner)
        name = Path(file.filename or "materi.txt").name
        if Path(name).suffix.lower() not in SUPPORTED:
            raise HTTPException(400, "Format didukung: .pdf, .pptx, .txt, .md")
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", name)
        dest = RAW_DIR / "uploads" / owner / safe
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(await file.read())
        try:
            new = ingest_file(dest, owner=owner)
        except Exception:
            dest.unlink(missing_ok=True)
            raise HTTPException(422, "File tidak dapat dibaca. Pastikan formatnya benar (.pptx, bukan .ppt lama).")
        if not new:
            dest.unlink(missing_ok=True)
            raise HTTPException(422, "Tidak ada teks yang bisa dibaca. Jika isinya gambar hasil scan, "
                                     "ubah ke teks (OCR) terlebih dahulu.")
        retriever.replace_doc(new)
        orch.last_doc[owner] = new[0].doc
        audit.record("INGEST", f"{safe}: {len(new)} potongan", actor=role)
        return {"file": safe, "added": len(new), "topic": new[0].topic, "doc": new[0].doc,
                "topics": retriever.topics(owner)}

    @app.get("/api/v1/documents")
    def list_documents(x_owner: str = Header(default="")):
        return {"documents": retriever.documents(owner_of(x_owner))}

    @app.delete("/api/v1/documents/{doc}")
    def delete_document(doc: str, x_role: str = Header(default="mahasiswa"), x_owner: str = Header(default="")):
        role, owner = role_of(x_role), owner_of(x_owner)
        n = retriever.delete_doc(doc, owner)
        if not n:
            raise HTTPException(404, "Materi tidak ditemukan atau bukan milik Anda")
        for f in (RAW_DIR / "uploads" / owner).glob("*"):
            if doc_id(f.stem, owner) == doc:
                f.unlink(missing_ok=True)
        audit.record("DELETE", f"materi {doc}: {n} potongan", actor=role)
        return {"deleted": doc, "chunks": n}

    @app.post("/api/v1/summary")
    def summary(body: SummaryIn, x_role: str = Header(default="mahasiswa"), x_owner: str = Header(default="")):
        return orch.handle(None, "ringkas " + body.query, role_of(x_role), owner_of(x_owner), body.doc)

    @app.post("/api/v1/plan")
    def plan(body: PlanIn, x_role: str = Header(default="mahasiswa")):
        role = role_of(x_role)
        try:
            result = generate_study_plan(body.topics, body.days, body.minutes_per_day)
        except ValueError as e:
            raise HTTPException(400, str(e))
        audit.record("TOOL", f"study_planner: {len(body.topics)} topik, {body.days} hari", actor=role)
        return {"plan": result}

    @app.post("/api/v1/roadmap")
    def roadmap(body: RoadmapIn, x_role: str = Header(default="mahasiswa")):
        role = role_of(x_role)
        res = build_roadmap(body.goal, body.level, llm)
        audit.record("TOOL", f"learning_roadmap ({res['mode']})", actor=role)
        return res

    @app.post("/api/v1/quiz")
    def quiz_create(body: QuizIn, x_role: str = Header(default="mahasiswa"), x_owner: str = Header(default="")):
        role = role_of(x_role)
        try:
            res = quizzes.create(body.topic, body.level, body.count, owner_of(x_owner), body.doc)
        except KeyError as e:
            raise HTTPException(404, str(e).strip("'\""))
        except LLMRequired as e:
            raise HTTPException(503, str(e))
        except QuizFailed as e:
            raise HTTPException(502, str(e))
        audit.record("TOOL", f"quiz_generator ({res['mode']}): {len(res['questions'])} soal", actor=role)
        return res

    @app.post("/api/v1/quiz/{quiz_id}/answer")
    def quiz_answer(quiz_id: str, body: AnswerIn, x_role: str = Header(default="mahasiswa")):
        role = role_of(x_role)
        try:
            res = quizzes.grade(quiz_id, [a if a is not None else -1 for a in body.answers])
        except KeyError:
            raise HTTPException(404, "Kuis tidak ditemukan")
        attempts.append({"skor": res["skor"], "total": res["total"], "weak": res["topik_perlu_diulang"],
                         "per_topik": res["per_topik"]})
        audit.record("EXAM_PREP", f"skor {res['skor']}/{res['total']}; ulangi: {res['topik_perlu_diulang']}", actor=role)
        return res

    @app.get("/api/v1/schedule")
    def schedule(day: str | None = None, x_role: str = Header(default="mahasiswa")):
        role = role_of(x_role)
        try:
            args = {"day": day} if day else {}
            res = tools.execute("get_schedule", role, **args)
        except PermissionError as e:
            audit.record("DENIED", str(e), actor=role)
            raise HTTPException(403, str(e))
        audit.record("TOOL", "get_schedule", actor=role)
        return res

    @app.post("/api/v1/feedback")
    def give_feedback(body: FeedbackIn, x_role: str = Header(default="mahasiswa")):
        role = role_of(x_role)
        feedback[body.rating] += 1
        audit.record("FEEDBACK", f"{body.rating}: {body.excerpt[:80]}", actor=role, session_id=body.session_id)
        return {"ok": True, **feedback}

    @app.get("/api/v1/stats")
    def stats(x_owner: str = Header(default="")):
        vis = retriever.visible(owner_of(x_owner))
        m = orch.metrics
        by_type: dict[str, int] = {}
        for e in audit.events():
            by_type[e["event_type"]] = by_type.get(e["event_type"], 0) + 1
        weak: dict[str, int] = {}
        for a in attempts:
            for t in a["weak"]:
                weak[t] = weak.get(t, 0) + 1
        mastery: dict[str, list[int]] = {}
        for a in attempts:
            for t, v in a["per_topik"].items():
                m_ = mastery.setdefault(t, [0, 0])
                m_[0] += v["benar"]
                m_[1] += v["total"]
        pct = [a["skor"] / a["total"] for a in attempts if a["total"]]
        return {
            "materi": {"sumber": len({c.source for c in vis}), "potongan": len(vis),
                       "topik": retriever.topics(owner_of(x_owner))},
            "chat": {"dijawab": m["answered"], "ditolak": m["refused"],
                     "rata_keyakinan": round(m["conf_sum"] / m["answered"], 2) if m["answered"] else 0},
            "kuis": {"percobaan": len(attempts), "rata_skor": round(sum(pct) / len(pct), 2) if pct else 0,
                     "terakhir": attempts[-1] if attempts else None, "topik_lemah": weak},
            "penguasaan": {t: round(b / n, 2) for t, (b, n) in mastery.items() if n},
            "umpan_balik": dict(feedback),
            "audit": {"total": sum(by_type.values()), "per_jenis": by_type},
            "llm": llm.available,
        }

    @app.get("/api/v1/sources/{chunk_id}")
    def source(chunk_id: str, x_owner: str = Header(default="")):
        c = retriever.get(chunk_id)
        if c is None or c.owner not in ("", owner_of(x_owner)):
            raise HTTPException(404, "Sumber tidak ditemukan")
        return {"id": c.id, "topic": c.topic, "source": c.source, "loc": c.loc, "text": c.text}

    @app.get("/api/v1/audit")
    def audit_log(format: str = Query(default="json"), x_role: str = Header(default="mahasiswa")):
        role = role_of(x_role)
        if role != "admin":
            raise HTTPException(403, "Audit log hanya untuk admin")
        events = audit.events()
        if format == "csv":
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=["timestamp", "event_type", "actor", "session_id", "detail"])
            w.writeheader()
            w.writerows(events)
            return Response(buf.getvalue(), media_type="text/csv")
        return {"events": events}

    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
    return app


app = create_app()
