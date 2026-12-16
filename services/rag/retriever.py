"""Retriever hibrida sederhana (versi prototipe).

Tahapan: normalisasi + stemming ringan bahasa Indonesia -> kecocokan kata kunci (coverage)
-> peringkat ulang dengan BM25 (reranking). Embedding/vector DB tetap menjadi arah pengembangan
berikutnya (Bab 5.4). Skor yang dipakai untuk ambang kepercayaan = coverage (0..1).
"""
import math
import re
from collections import Counter
from dataclasses import dataclass

from services.rag.ingest import Chunk

STOP = set(
    "yang dan apa itu dari untuk dengan adalah jelaskan tentang bagaimana cara kerja modul pada "
    "ini atau saya tolong buatkan kenapa mengapa apakah sebutkan perbedaan antara ringkas rangkum "
    "siapa berapa".split()
)
PREFIX = ("meng", "meny", "peng", "peny", "men", "mem", "pen", "pem", "me", "pe", "ber", "ter", "di", "ke", "se")
SUFFIX = ("nya", "lah", "kan", "an", "i")


def stem(w: str) -> str:
    """Stemming ringan: buang satu akhiran dan satu awalan umum (cukup untuk mencocokkan variasi kata)."""
    if len(w) <= 3:
        return w
    for s in SUFFIX:
        if w.endswith(s) and len(w) - len(s) >= 3:
            w = w[: -len(s)]
            break
    for p in PREFIX:
        if w.startswith(p) and len(w) - len(p) >= 3:
            return w[len(p):]
    return w


def tokenize(text: str) -> list[str]:
    words = re.sub(r"[^a-z0-9\s]", " ", text.lower()).split()
    return [stem(w) for w in words if len(w) > 2 and w not in STOP]


def spread(items: list, n: int) -> list:
    """Ambil n item yang tersebar merata (agar sampel mewakili seluruh dokumen)."""
    if len(items) <= n:
        return list(items)
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)]


@dataclass
class Hit:
    chunk: Chunk
    score: float          # coverage 0..1
    bm25: float = 0.0     # dipakai untuk peringkat ulang


class Retriever:
    def __init__(self, chunks=None):
        self.chunks: list[Chunk] = list(chunks or [])
        self._idx = None

    def add(self, chunks: list[Chunk]) -> None:
        self.chunks.extend(chunks)
        self._idx = None

    def replace_doc(self, chunks: list[Chunk]) -> None:
        """Unggah ulang file yang sama menggantikan potongan lamanya (tanpa duplikat)."""
        keys = {(c.doc, c.owner) for c in chunks}
        self.chunks = [c for c in self.chunks if (c.doc, c.owner) not in keys] + list(chunks)
        self._idx = None

    def delete_doc(self, doc: str, owner: str) -> int:
        before = len(self.chunks)
        self.chunks = [c for c in self.chunks if not (c.doc == doc and c.owner == owner and owner)]
        self._idx = None
        return before - len(self.chunks)

    def visible(self, owner: str = "") -> list[Chunk]:
        """Materi bersama + materi milik pengguna ini."""
        return [c for c in self.chunks if c.owner in ("", owner)]

    def doc_chunks(self, doc: str, owner: str = "") -> list[Chunk]:
        return [c for c in self.visible(owner) if c.doc == doc]

    def documents(self, owner: str = "") -> list[dict]:
        out: dict = {}
        for c in self.visible(owner):
            d = out.setdefault((c.doc, c.owner), {"doc": c.doc, "source": c.source, "topic": c.topic,
                                                   "chunks": 0, "shared": c.owner == ""})
            d["chunks"] += 1
        return list(out.values())

    def get(self, chunk_id: str):
        return next((c for c in self.chunks if c.id == chunk_id), None)

    def topics(self, owner: str = "") -> list[str]:
        return sorted({c.topic for c in self.visible(owner)})

    def topic_chunks(self, topic: str, owner: str = "") -> list[Chunk]:
        return [c for c in self.visible(owner) if c.topic == topic]

    def _index(self):
        if self._idx is None:
            tf = {c.id: Counter(tokenize(c.text)) for c in self.chunks}
            n = max(len(self.chunks), 1)
            df = Counter(t for cnt in tf.values() for t in cnt)
            idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
            avg = sum(sum(c.values()) for c in tf.values()) / n or 1
            self._idx = (tf, idf, avg)
        return self._idx

    def search(self, query: str, exclude=None, owner: str = "", doc=None) -> list[Hit]:
        exclude = exclude or set()
        qt = list(dict.fromkeys(tokenize(query)))
        if not qt:
            return []
        tf, idf, avg = self._index()
        hits = []
        for c in self.chunks:
            if c.id in exclude or c.owner not in ("", owner) or (doc and c.doc != doc):
                continue
            cnt = tf[c.id]
            matched = [t for t in qt if t in cnt]
            if not matched:
                continue
            ln, k1, b = sum(cnt.values()), 1.5, 0.75
            bm = sum(idf[t] * cnt[t] * (k1 + 1) / (cnt[t] + k1 * (1 - b + b * ln / avg)) for t in matched)
            hits.append(Hit(c, len(matched) / len(qt), bm))
        return sorted(hits, key=lambda h: (h.score, h.bm25), reverse=True)

    @staticmethod
    def select(hits: list[Hit], threshold: float, max_chunks: int = 2, rel: float = 0.75) -> list[Hit]:
        if not hits or hits[0].score < threshold:
            return []
        best, best_bm = hits[0].score, hits[0].bm25
        # potongan tambahan harus cukup dekat dengan yang terbaik, baik dari coverage maupun BM25 (reranking)
        keep = [h for h in hits if h.score >= best * rel and h.score >= threshold and h.bm25 >= best_bm * 0.5]
        return keep[:max_chunks]
