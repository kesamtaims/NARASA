"""Menguji pembacaan PDF (per halaman) dan PPTX (per slide)."""
from pptx import Presentation

from services.rag.ingest import ingest_file


def make_pptx(path):
    prs = Presentation()
    s1 = prs.slides.add_slide(prs.slide_layouts[1])
    s1.shapes.title.text = "Pengantar Machine Learning"
    s1.placeholders[1].text = "Supervised learning memakai data berlabel.\nUnsupervised learning mencari pola tanpa label."
    s2 = prs.slides.add_slide(prs.slide_layouts[1])
    s2.shapes.title.text = "Evaluasi Model"
    s2.placeholders[1].text = "Overfitting terjadi ketika model terlalu menghafal data latih."
    prs.save(path)


def make_pdf(path, pages):
    objs = ["<< /Type /Catalog /Pages 2 0 R >>",
            "<< /Type /Pages /Kids [%s] /Count %d >>" % (" ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages))), len(pages)),
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i, t in enumerate(pages):
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {5 + 2 * i} 0 R "
                    "/Resources << /Font << /F1 3 0 R >> >> >>")
        stream = f"BT /F1 12 Tf 50 780 Td ({t}) Tj ET"
        objs.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offs).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    path.write_bytes(out)


def test_pptx_satu_chunk_per_slide(tmp_path):
    f = tmp_path / "kuliah_ml.pptx"
    make_pptx(f)
    chunks = ingest_file(f)
    assert [c.loc for c in chunks] == ["slide 1", "slide 2"]
    assert "Supervised learning" in chunks[0].text and chunks[0].topic == "kuliah ml"


def test_pdf_dibaca_per_halaman(tmp_path):
    f = tmp_path / "catatan.pdf"
    make_pdf(f, ["Stack adalah struktur data dengan prinsip last in first out.", "Queue memakai prinsip first in first out."])
    chunks = ingest_file(f)
    assert [c.loc for c in chunks] == ["hlm. 1", "hlm. 2"]
    assert chunks[0].source == "catatan.pdf"
