"""Menguji materi unggahan: berulang, terpisah per pengguna, ringkasan per file, kuis dari file."""
import shutil
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "unit"))
from test_ingest_files import make_pptx  # noqa: E402

from apps.api.main import create_app  # noqa: E402
from services.agent.llm import LLM  # noqa: E402
from services.settings import RAW_DIR  # noqa: E402

A, B = {"X-Owner": "pengguna-a"}, {"X-Owner": "pengguna-b"}


class FakeLLM:
    available = True

    def complete(self, prompt, system=None, max_tokens=900):
        return "Overfitting terjadi saat model menghafal data latih [1]."

    def complete_json(self, prompt, system=None, max_tokens=1200):
        if "soal pilihan ganda" in prompt:
            return [{"q": f"Soal {i}?", "o": ["a", "b", "c", "d"], "a": 1, "w": "pembahasan"} for i in range(5)]
        return {"grounded": True, "catatan": "uji"}


@pytest.fixture()
def apps(tmp_path):
    shutil.rmtree(RAW_DIR / "uploads", ignore_errors=True)
    pptx = tmp_path / "uji_ml.pptx"
    make_pptx(pptx)
    yield TestClient(create_app(LLM(enabled=False))), TestClient(create_app(FakeLLM())), pptx.read_bytes()
    shutil.rmtree(RAW_DIR / "uploads", ignore_errors=True)


def up(client, name, data, headers):
    return client.post("/api/v1/documents", files={"file": (name, data)}, headers=headers)


def test_unggah_berulang_dan_daftar_materi(apps):
    c, _, pptx = apps
    d1 = up(c, "uji_ml.pptx", pptx, A).json()
    d2 = up(c, "catatan.txt", b"Stack adalah struktur data dengan prinsip last in first out.", A).json()
    assert d1["doc"] != d2["doc"]
    up(c, "uji_ml.pptx", pptx, A)  # unggah ulang file yang sama tidak menggandakan
    own = [d for d in c.get("/api/v1/documents", headers=A).json()["documents"] if not d["shared"]]
    assert sorted(d["source"] for d in own) == ["catatan.txt", "uji_ml.pptx"]
    assert [d["chunks"] for d in own if d["source"] == "uji_ml.pptx"] == [2]


def test_materi_terpisah_antar_pengguna(apps):
    c, _, pptx = apps
    doc = up(c, "uji_ml.pptx", pptx, A).json()["doc"]
    mine = c.post("/api/v1/chat", json={"message": "Apa itu overfitting"}, headers=A).json()
    other = c.post("/api/v1/chat", json={"message": "Apa itu overfitting"}, headers=B).json()
    assert mine["citations"] and mine["citations"][0]["loc"] == "slide 2"
    assert other["citations"] == []
    assert not [d for d in c.get("/api/v1/documents", headers=B).json()["documents"] if not d["shared"]]
    assert c.delete(f"/api/v1/documents/{doc}", headers=B).status_code == 404
    assert c.get(f"/api/v1/sources/{mine['citations'][0]['chunk_id']}", headers=B).status_code == 404


def test_ringkas_hanya_file_yang_dipilih(apps):
    c, _, pptx = apps
    d1 = up(c, "uji_ml.pptx", pptx, A).json()["doc"]
    up(c, "catatan.txt", b"Stack adalah struktur data dengan prinsip last in first out.", A)
    r = c.post("/api/v1/chat", json={"message": "Ringkas file ini", "doc": d1}, headers=A).json()
    assert {x["source"] for x in r["citations"]} == {"uji_ml.pptx"} and len(r["citations"]) == 2
    assert c.post("/api/v1/summary", json={"doc": d1}, headers=A).json()["citations"]


def test_perintah_kuis_di_chat_membawa_file_aktif(apps):
    c, _, pptx = apps
    doc = up(c, "uji_ml.pptx", pptx, A).json()["doc"]
    r = c.post("/api/v1/chat", json={"message": "buat kuis dari file ini", "doc": doc}, headers=A).json()
    assert r["action"] == "kuis" and r["doc"] == doc


def test_kuis_dari_file_butuh_claude(apps):
    no_ai, ai, pptx = apps
    doc = up(ai, "uji_ml.pptx", pptx, A).json()["doc"]
    up(no_ai, "uji_ml.pptx", pptx, A)
    r = no_ai.post("/api/v1/quiz", json={"doc": doc}, headers=A)
    assert r.status_code == 503 and "API key" in r.json()["detail"]
    q = ai.post("/api/v1/quiz", json={"doc": doc, "count": 5}, headers=A)
    assert q.status_code == 200 and q.json()["mode"] == "llm" and len(q.json()["questions"]) == 5
    assert "a" not in q.json()["questions"][0]
    res = ai.post(f"/api/v1/quiz/{q.json()['quiz_id']}/answer", json={"answers": [1] * 5}, headers=A).json()
    assert res["skor"] == 5
    assert ai.get("/api/v1/stats", headers=A).json()["penguasaan"] == {"uji ml": 1.0}
    assert ai.post("/api/v1/quiz", json={"doc": doc}, headers=B).status_code == 404  # bukan milik B


def test_hapus_materi(apps):
    c, _, pptx = apps
    doc = up(c, "uji_ml.pptx", pptx, A).json()["doc"]
    assert c.delete(f"/api/v1/documents/{doc}", headers=A).json()["chunks"] == 2
    assert not [d for d in c.get("/api/v1/documents", headers=A).json()["documents"] if not d["shared"]]
    assert c.post("/api/v1/chat", json={"message": "Apa itu overfitting"}, headers=A).json()["citations"] == []
