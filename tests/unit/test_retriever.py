from pathlib import Path

from services.rag.ingest import ingest_directory
from services.rag.retriever import Retriever

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"


def make():
    return Retriever(ingest_directory(RAW))


def test_ingest_membaca_metadata():
    chunks = ingest_directory(RAW)
    assert chunks and all(c.source and c.topic for c in chunks)
    assert {"Algoritma", "Basis Data", "Jaringan Komputer"} <= {c.topic for c in chunks}


def test_pertanyaan_dalam_materi_ditemukan():
    r = make()
    picks = r.select(r.search("Jelaskan quicksort"), 0.3)
    assert picks and picks[0].chunk.topic == "Algoritma"


def test_pertanyaan_di_luar_materi_ditolak():
    r = make()
    assert r.select(r.search("Siapa presiden Indonesia"), 0.3) == []


def test_exclude_tidak_mengulang_potongan():
    r = make()
    first = r.select(r.search("quicksort"), 0.3)
    seen = {h.chunk.id for h in first}
    again = r.search("quicksort", exclude=seen)
    assert all(h.chunk.id not in seen for h in again)


def test_stemming_mencocokkan_variasi_kata():
    from services.rag.retriever import stem
    assert stem("mensyaratkan") == stem("syarat")
    assert stem("membagi") == stem("bagi")


def test_bm25_dipakai_sebagai_peringkat_ulang():
    r = make()
    hits = r.search("quicksort pivot")
    assert hits[0].bm25 >= hits[-1].bm25 or hits[0].score > hits[-1].score
