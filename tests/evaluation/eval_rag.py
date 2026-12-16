"""Evaluasi retrieval dengan golden set (Bab 6.4).

Jalankan:  python tests/evaluation/eval_rag.py
Metrik: Recall@3 untuk pertanyaan dalam materi, dan refusal rate untuk pertanyaan di luar materi.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from services.rag.ingest import ingest_directory  # noqa: E402
from services.rag.retriever import Retriever  # noqa: E402
from services.settings import RAW_DIR, SCORE_THRESHOLD  # noqa: E402


def evaluate(golden_path: Path = ROOT / "data" / "eval" / "golden_set.json", k: int = 3) -> dict:
    retr = Retriever(ingest_directory(RAW_DIR))
    items = json.loads(golden_path.read_text(encoding="utf-8"))
    inside = [i for i in items if i["expected_source"]]
    outside = [i for i in items if not i["expected_source"]]
    hit = 0
    for i in inside:
        picks = retr.select(retr.search(i["question"]), SCORE_THRESHOLD, max_chunks=k)
        hit += any(i["expected_source"] in h.chunk.source for h in picks)
    refused = sum(1 for i in outside if not retr.select(retr.search(i["question"]), SCORE_THRESHOLD))
    return {"recall_at_k": hit / len(inside), "refusal_rate": refused / len(outside),
            "n_inside": len(inside), "n_outside": len(outside), "k": k}


if __name__ == "__main__":
    r = evaluate()
    print(json.dumps(r, indent=2))
    sys.exit(0 if r["recall_at_k"] >= 0.9 and r["refusal_rate"] == 1.0 else 1)
