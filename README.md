# NARASA – Neural Academic Resource Advisor and Study Assistant (prototipe)

Agen pendamping belajar berbasis LLM + RAG. Struktur folder mengikuti Lampiran B proposal.

## Menjalankan di VS Code

1. Buka folder `narasa` di VS Code (File > Open Folder).
2. Buat virtual environment dan pasang dependensi (terminal VS Code):

   ```bash
   python -m venv .venv
   # Windows:  .venv\Scripts\activate      macOS/Linux:  source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. (Opsional) aktifkan Claude: salin `.env.example` menjadi `.env`, isi `ANTHROPIC_API_KEY`.
   Tanpa API key aplikasi tetap jalan dalam **mode kutipan sumber**.
4. Jalankan server:

   ```bash
   uvicorn apps.api.main:app --reload
   ```
   Atau tekan F5 dan pilih konfigurasi **NARASA API (uvicorn)**.
5. Buka http://localhost:8000 (web) dan http://localhost:8000/docs (dokumentasi API).

## Pengujian

```bash
pytest                                  # semua test
python tests/evaluation/eval_rag.py     # Recall@k dan refusal rate dari golden set
```

## Struktur

```
narasa/
├── apps/
│   ├── web/            antarmuka chat, kuis, planner, roadmap, audit log
│   └── api/            FastAPI (API gateway)
├── services/
│   ├── agent/          orchestrator, memory, audit, llm adapter, prompts
│   ├── rag/            ingest, chunker, retriever
│   ├── planner/        study planner dan roadmap
│   ├── quiz/           quiz generator dan penilaian
│   ├── tools/          tool registry + jadwal kuliah (read-only)
│   └── verifier/       pemeriksaan jawaban terhadap sumber
├── data/
│   ├── raw/            modul contoh (tambahkan materi Anda di sini)
│   ├── processed/      hasil chunking (chunks.json)
│   └── eval/           golden set pertanyaan
├── infra/
│   ├── docker/         Dockerfile dan docker-compose
│   └── monitoring/     rencana observability
├── tests/
│   ├── unit/  integration/  evaluation/
└── docs/
    ├── architecture/   diagram draw.io
    └── api/            daftar endpoint
```

## Menambah materi sendiri

Taruh file `.pdf`, `.pptx`, `.txt`, atau `.md` di `data/raw/` lalu restart server (atau unggah langsung lewat web). PDF dibaca per halaman dan PPTX per slide, sehingga sumber ditampilkan lengkap dengan nomor halaman/slide. Untuk `.txt/.md`,
baris pertama boleh berisi header agar sumber dan topiknya rapi:

```
SUMBER: Modul Sistem Operasi, Bab 2
TOPIK: Sistem Operasi
```

## Materi unggahan

Di Chat Belajar, klik tombol klip untuk melampirkan PDF/PPTX (bisa banyak file, berkali-kali). Setelah unggah muncul pilihan **Ringkas file ini**, **Buat kuis dari file ini**, dan **Tanya isi file ini**. Materi terikat ke browser pemiliknya, jadi unggahan satu pengguna tidak terlihat oleh pengguna lain. **Kuis dari file membutuhkan `ANTHROPIC_API_KEY`** di file `.env`; tanpa key, menu Kuis hanya memakai soal contoh.

## Batasan prototipe

- PDF/PPT hasil scan (berupa gambar) tidak terbaca karena belum ada OCR; gambar, grafik, dan diagram pada slide juga tidak dibaca. Format `.ppt` lama harus disimpan ulang sebagai `.pptx`.

- Pencarian materi berbasis kata kunci (belum embedding dan vector database).
- Peran pengguna hanya lewat header `X-Role`; belum ada login/JWT.
- Memory sesi, kuis, dan audit log disimpan di memori (hilang saat server restart).
- Konfigurasi Docker belum diuji dalam pembuatan project ini.
