"""Agent Orchestrator: intent -> rencana -> retrieval/tool -> LLM -> verifikasi -> audit (Bab 5.5)."""
import re

from services.agent import prompts
from services.rag.retriever import Retriever, spread
from services.settings import MAX_RETRY, SCORE_THRESHOLD

PLAN = re.compile(r"rencana|jadwal belajar")
QUIZ = re.compile(r"kuis|soal|latihan")
ROAD = re.compile(r"roadmap|peta belajar")
SCHED = re.compile(r"jadwal|kalender")
SUMM = re.compile(r"ringkas|rangkum")
FOLLOW = re.compile(r"lanjut|contoh|detail|lagi")

NOT_FOUND = ("Pertanyaan ini tidak ditemukan di materi yang tersedia, jadi saya tidak memberi jawaban "
             "yang tidak bisa diverifikasi. Coba tanyakan ke dosen, atau tambahkan materinya lewat unggah dokumen.")


class Orchestrator:
    def __init__(self, retriever: Retriever, llm, verifier, audit, sessions, tools):
        self.retriever, self.llm, self.verifier = retriever, llm, verifier
        self.audit, self.sessions, self.tools = audit, sessions, tools
        self.last_doc: dict[str, str] = {}  # pemilik -> id file yang terakhir diunggah
        self.metrics = {"answered": 0, "refused": 0, "conf_sum": 0.0}

    def classify(self, text: str) -> str:
        t = text.lower()
        for name, rx in (("rencana_belajar", PLAN), ("kuis", QUIZ), ("roadmap", ROAD),
                         ("cek_jadwal", SCHED), ("ringkas", SUMM)):
            if rx.search(t):
                return name
        return "tanya_materi"

    def handle(self, session_id, message: str, role: str = "mahasiswa", owner: str = "", doc: str | None = None) -> dict:
        s = self.sessions.get(session_id)

        def log(ev, d):
            self.audit.record(ev, d, actor=role, session_id=s.session_id)

        intent = self.classify(message)
        query = message
        if intent == "tanya_materi" and FOLLOW.search(message.lower()) and s.last_query:
            # buang kata penanda lanjutan agar yang dinilai hanyalah topik pertanyaannya
            cleaned = re.sub(r"lanjut|contoh|detail|lagi|lebih", " ", message.lower())
            own = self.retriever.search(cleaned, owner=owner, doc=doc)
            if not own or own[0].score < SCORE_THRESHOLD:
                intent, query = "lanjutan", s.last_query
                log("MEMORY", f'konteks sebelumnya dipakai: "{s.last_query}"')
        log("INTENT", intent)

        base = {"session_id": s.session_id, "intent": intent, "citations": [], "confidence": 0.0,
                "verified": None, "verification_note": "", "mode": "none", "action": None, "doc": doc}

        if intent in ("rencana_belajar", "kuis", "roadmap"):
            tab = {"rencana_belajar": "Study Planner", "kuis": "Kuis", "roadmap": "Roadmap"}[intent]
            ans = ("Baik, saya buatkan kuis dari materi yang sedang aktif." if intent == "kuis" and doc
                   else f"Silakan buka menu {tab} untuk menyusunnya.")
            return {**base, "mode": "action", "action": intent, "answer": ans}

        if intent == "cek_jadwal":
            try:
                res = self.tools.execute("get_schedule", role)
                log("TOOL", "get_schedule")
                lines = [f"{i['hari']}: {i['mata_kuliah']} ({i['jam']}, {i['ruang']})" for i in res["items"]]
                return {**base, "mode": "tool",
                        "answer": "Jadwal kuliah (read-only):\n" + "\n".join(lines) + f"\nDiambil: {res['retrieved_at']}"}
            except PermissionError as e:
                log("DENIED", str(e))
                return {**base, "mode": "denied", "answer": "Peran Anda tidak memiliki izin untuk fitur ini."}

        hits = self.retriever.search(query, exclude=s.shown if intent == "lanjutan" else None, owner=owner, doc=doc)
        picks = self.retriever.select(hits, SCORE_THRESHOLD)
        summary = intent == "ringkas"
        target = doc or (None if picks else self.last_doc.get(owner))
        if summary and target and (doc or not picks):
            pool = self.retriever.doc_chunks(target, owner)       # ringkas satu file utuh
        elif summary and picks:
            pool = self.retriever.topic_chunks(picks[0].chunk.topic, owner)
        else:
            pool = []
        if not picks and not pool:
            log("ESCALATE", "tidak ada sumber relevan; jawaban tidak dikarang")
            self.metrics["refused"] += 1
            ans = ("Semua bagian materi tentang topik ini sudah saya tampilkan."
                   if intent == "lanjutan" else NOT_FOUND)
            return {**base, "answer": ans}
        evidence = spread(pool, 12) if summary else [h.chunk for h in picks]  # sampel tersebar untuk file tebal
        conf = round(picks[0].score, 2) if picks else 1.0
        log("RETRIEVE", f"{len(evidence)} potongan, skor terbaik {conf}")
        self.metrics["answered"] += 1
        self.metrics["conf_sum"] += conf

        answer, mode, verdict = "", "extractive", None
        for attempt in range(MAX_RETRY + 1):
            text = None
            if self.llm.available:
                text = self.llm.complete(
                    prompts.answer_prompt(message, evidence, s.history, summary, strict=attempt > 0),
                    system=prompts.SYSTEM)
            if text:
                mode, answer = "llm", text
                log("LLM", f"jawaban disusun dari {len(evidence)} sumber (percobaan {attempt + 1})")
            else:
                if self.llm.available:
                    log("ERROR", "LLM gagal, memakai kutipan sumber")
                mode = "extractive"
                answer = ("\n".join("• " + c.text for c in evidence) if summary
                          else " ".join(c.text for c in evidence))
            verdict = self.verifier.check(answer, evidence)
            log("VERIFY", f"{verdict.method}: grounded={verdict.grounded} {verdict.note}".strip())
            if verdict.grounded is not False:
                break

        s.history += [("Mahasiswa", message), ("NARASA", answer)]
        s.shown.update(c.id for c in evidence)
        if intent != "lanjutan":
            s.last_query = message

        cites = [{"n": i, "source": c.source, "loc": c.loc, "topic": c.topic, "chunk_id": c.id}
                 for i, c in enumerate(evidence, 1)]
        return {**base, "mode": mode, "answer": answer, "citations": cites, "confidence": conf,
                "verified": verdict.grounded, "verification_note": verdict.note}
