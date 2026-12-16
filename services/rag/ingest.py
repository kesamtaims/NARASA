"""Pipeline ingestion: baca dokumen -> pecah -> beri metadata -> simpan."""
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from services.rag.chunker import split_text, split_windows

SUPPORTED = {".txt", ".md", ".pdf", ".pptx"}


@dataclass
class Chunk:
    id: str
    topic: str
    source: str
    text: str
    loc: str = ""  # lokasi dalam dokumen: "hlm. 3" atau "slide 5"
    doc: str = ""  # id dokumen (satu per file unggahan)
    owner: str = ""  # "" = materi bersama; selain itu = pemilik unggahan


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "dokumen"


def parse_document(text: str):
    """Baca header opsional 'SUMBER:' dan 'TOPIK:' di awal dokumen."""
    meta, lines, start = {}, text.splitlines(), 0
    for i, line in enumerate(lines):
        m = re.match(r"^(SUMBER|TOPIK):\s*(.+)$", line.strip(), re.I)
        if not m:
            break
        meta[m.group(1).upper()] = m.group(2).strip()
        start = i + 1
    return meta, "\n".join(lines[start:])


def pretty(name: str) -> str:
    return re.sub(r"[_\-]+", " ", Path(name).stem).strip() or "Materi Saya"


def read_units(path: Path) -> list[tuple[str, str]]:
    """Baca file menjadi unit (lokasi, teks): halaman untuk PDF, slide untuk PPTX."""
    suf = path.suffix.lower()
    if suf == ".pdf":
        from pypdf import PdfReader
        return [(f"hlm. {i + 1}", p.extract_text() or "") for i, p in enumerate(PdfReader(str(path)).pages)]
    if suf == ".pptx":
        from pptx import Presentation
        out = []
        for i, slide in enumerate(Presentation(str(path)).slides):
            lines = []
            for sh in slide.shapes:
                if sh.has_text_frame:
                    lines += [p.text.strip() for p in sh.text_frame.paragraphs if p.text.strip()]
                elif getattr(sh, "has_table", False) and sh.has_table:
                    lines += [" | ".join(c.text.strip() for c in row.cells) for row in sh.table.rows]
            out.append((f"slide {i + 1}", "\n".join(lines)))
        return out
    return [("", path.read_text(encoding="utf-8", errors="ignore"))]


def read_file(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
    return path.read_text(encoding="utf-8", errors="ignore")


def doc_id(stem: str, owner: str = "") -> str:
    return slug(stem) + (f"-{owner[:8]}" if owner else "")


def ingest_text(name: str, text: str, topic=None, source=None, owner: str = "") -> list[Chunk]:
    meta, body = parse_document(text)
    src = source or meta.get("SUMBER") or name
    top = topic or meta.get("TOPIK") or pretty(name)
    base = doc_id(Path(name).stem, owner)
    return [Chunk(f"{base}-{i + 1}", top, src, t, "", base, owner) for i, t in enumerate(split_text(body))]


def ingest_file(path: Path, topic=None, source=None, owner: str = "") -> list[Chunk]:
    """Ingest satu file. PDF dipecah per halaman, PPTX per slide, TXT/MD per kalimat."""
    suf = path.suffix.lower()
    if suf in (".txt", ".md"):
        return ingest_text(path.name, read_file(path), topic, source, owner)
    base, top, src = doc_id(path.stem, owner), topic or pretty(path.name), source or path.name
    chunks: list[Chunk] = []
    for label, text in read_units(path):
        text = text.strip()
        if suf == ".pptx":
            parts = [text] if 15 <= len(text) <= 700 else split_windows(text.replace("\n", "\n\n")) if len(text) > 700 else []
        else:
            parts = split_windows(text)
        for part in parts:
            chunks.append(Chunk(f"{base}-{len(chunks) + 1}", top, src, part, label, base, owner))
    return chunks


def ingest_directory(raw_dir: Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    if not raw_dir.exists():
        return chunks
    for p in sorted(raw_dir.rglob("*")):
        if p.suffix.lower() in SUPPORTED and not p.name.startswith("_"):
            rel = p.relative_to(raw_dir).parts
            owner = rel[1] if len(rel) >= 3 and rel[0] == "uploads" else ""  # uploads/<pemilik>/<file>
            chunks += ingest_file(p, owner=owner)
    return chunks


def save_processed(chunks: list[Chunk], processed_dir: Path) -> None:
    try:
        processed_dir.mkdir(parents=True, exist_ok=True)
        (processed_dir / "chunks.json").write_text(
            json.dumps([asdict(c) for c in chunks], ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass
