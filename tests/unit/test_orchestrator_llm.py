"""Menguji jalur LLM dengan LLM palsu (tanpa API key)."""
from pathlib import Path

from services.agent.audit import AuditLog
from services.agent.memory import SessionStore
from services.agent.orchestrator import Orchestrator
from services.rag.ingest import ingest_directory
from services.rag.retriever import Retriever
from services.tools import build_registry
from services.verifier.verifier import Verifier

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"


class FakeLLM:
    available = True

    def __init__(self, verdicts):
        self.verdicts, self.calls = list(verdicts), 0

    def complete(self, prompt, system=None, max_tokens=900):
        self.calls += 1
        return "Quicksort memakai pivot untuk membagi data [1]."

    def complete_json(self, prompt, system=None, max_tokens=1200):
        return {"grounded": self.verdicts.pop(0), "catatan": "uji"}


def build(llm):
    return Orchestrator(Retriever(ingest_directory(RAW)), llm, Verifier(llm), AuditLog(), SessionStore(), build_registry())


def test_llm_dipakai_dan_diverifikasi():
    llm = FakeLLM([True])
    r = build(llm).handle(None, "Jelaskan quicksort")
    assert r["mode"] == "llm" and r["verified"] is True and r["citations"]


def test_retry_saat_verifikasi_gagal_lalu_lolos():
    llm = FakeLLM([False, True])
    r = build(llm).handle(None, "Jelaskan quicksort")
    assert llm.calls == 2 and r["verified"] is True


def test_pertanyaan_lanjutan_memakai_memory():
    orch = build(FakeLLM([True, True, True]))
    first = orch.handle("s1", "Jelaskan quicksort")
    second = orch.handle("s1", "Jelaskan lebih lanjut")
    assert second["intent"] == "lanjutan"
    assert {c["chunk_id"] for c in second["citations"]}.isdisjoint({c["chunk_id"] for c in first["citations"]})
