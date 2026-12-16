# Arsitektur NARASA

Diagram (format draw.io, buka di https://app.diagrams.net):

- `NARASA-Diagram-Bab4.drawio` : Gambar 1 (arsitektur sistem), Gambar 2 (alur data), Gambar 3 (deployment)
- `NARASA-Diagram-Bab5.drawio` : Gambar 4 (diagram kelas), Gambar 5 (diagram urutan)

Pemetaan modul ke kode:

| Modul (Bab 4.2) | Lokasi kode |
|---|---|
| UI | apps/web |
| API Gateway | apps/api/main.py |
| Agent Orchestrator, Memory, Audit, LLM Adapter | services/agent |
| RAG Engine | services/rag |
| Planner & Quiz Service | services/planner, services/quiz |
| Tool Layer | services/tools |
| Verifier | services/verifier |

Perbedaan prototipe dengan rancangan: pencarian masih berbasis kata kunci (belum embedding/vector DB),
peran hanya lewat header (belum JWT), dan data sesi/audit disimpan di memori.
