from services.rag.ingest import Chunk
from services.verifier.verifier import Verifier, lexical_support

EV = [Chunk("x-1", "Algoritma", "Modul", "Quicksort memilih pivot lalu membagi data menjadi dua bagian.")]


def test_jawaban_sesuai_bukti_lolos():
    v = Verifier(llm=None).check("Quicksort memilih pivot lalu membagi data", EV)
    assert v.grounded is True and v.method == "lexical"


def test_jawaban_di_luar_bukti_gagal():
    v = Verifier(llm=None).check("Presiden pertama Indonesia adalah Soekarno pada tahun 1945", EV)
    assert v.grounded is False


def test_lexical_support_rasio():
    assert lexical_support("pivot", ["pivot"]) == 1.0
