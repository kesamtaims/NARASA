"""Verifier: memeriksa apakah jawaban didukung bukti (FR-09)."""
from dataclasses import dataclass

from services.agent import prompts
from services.rag.retriever import tokenize


@dataclass
class Verdict:
    grounded: bool | None
    note: str
    method: str


def lexical_support(answer: str, evidence_texts: list[str]) -> float:
    """Proporsi kata isi pada jawaban yang juga muncul di bukti."""
    words = [w for w in tokenize(answer) if len(w) > 3]
    if not words:
        return 1.0
    corpus = " ".join(evidence_texts).lower()
    return sum(1 for w in words if w in corpus) / len(words)


class Verifier:
    def __init__(self, llm=None, min_ratio: float = 0.6):
        self.llm, self.min_ratio = llm, min_ratio

    def check(self, answer: str, evidence) -> Verdict:
        if self.llm is not None and self.llm.available:
            res = self.llm.complete_json(prompts.verify_prompt(answer, evidence))
            if isinstance(res, dict) and "grounded" in res:
                return Verdict(bool(res["grounded"]), str(res.get("catatan", "")), "llm")
        ratio = lexical_support(answer, [c.text for c in evidence])
        return Verdict(ratio >= self.min_ratio, f"kecocokan kata {ratio:.0%}", "lexical")
