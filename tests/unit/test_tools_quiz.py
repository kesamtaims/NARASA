import pytest

from services.quiz.generator import QuizService
from services.rag.retriever import Retriever
from services.tools.registry import ToolRegistry, ToolSpec


def test_tool_ditolak_jika_peran_tidak_diizinkan():
    reg = ToolRegistry()
    reg.register(ToolSpec("hapus", "contoh transaksional", lambda: "ok", allowed_roles={"admin"}))
    with pytest.raises(PermissionError):
        reg.execute("hapus", "mahasiswa")
    assert reg.execute("hapus", "admin") == "ok"


def test_tool_di_luar_allow_list_ditolak():
    with pytest.raises(KeyError):
        ToolRegistry().execute("tidak_ada", "admin")


def test_argumen_tidak_valid_ditolak():
    reg = ToolRegistry()
    reg.register(ToolSpec("t", "x", lambda a=None: a, params={"a"}))
    with pytest.raises(ValueError):
        reg.execute("t", "admin", b=1)


def test_kuis_dibuat_dan_dinilai():
    svc = QuizService(Retriever(), llm=None)
    quiz = svc.create("Algoritma", count=2)
    assert quiz["mode"] == "bank" and len(quiz["questions"]) == 2
    assert "a" not in quiz["questions"][0]  # kunci jawaban tidak dibocorkan
    res = svc.grade(quiz["quiz_id"], [-1, -1])
    assert res["skor"] == 0 and res["topik_perlu_diulang"] == ["Algoritma"]
