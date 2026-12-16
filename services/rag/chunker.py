"""Pemecahan teks materi menjadi potongan (chunk) per kalimat."""
import re

MIN_LEN = 25


def split_text(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if len(p.strip()) >= MIN_LEN]


def split_windows(text: str, max_chars: int = 450) -> list[str]:
    """Untuk PDF: gabungkan baris yang terpotong, lalu kelompokkan kalimat menjadi potongan <= max_chars."""
    out = []
    for para in re.split(r"\n\s*\n", text):
        para = " ".join(para.split())
        if len(para) < MIN_LEN:
            continue
        cur = ""
        for sent in re.split(r"(?<=[.!?])\s+", para):
            if cur and len(cur) + len(sent) + 1 > max_chars:
                out.append(cur)
                cur = sent
            else:
                cur = (cur + " " + sent).strip()
        if len(cur) >= MIN_LEN:
            out.append(cur)
    return out
