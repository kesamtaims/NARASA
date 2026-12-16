# Daftar Endpoint NARASA (sesuai Bab 5.8)

Header `X-Owner` berisi ID acak per browser; materi yang diunggah hanya terlihat oleh pemiliknya (materi bersama di `data/raw/` terlihat semua orang).
Peran dikirim lewat header `X-Role` (`mahasiswa` | `dosen` | `admin`). Ini **placeholder** untuk RBAC;
autentikasi OAuth2/JWT belum diimplementasikan. Dokumentasi interaktif: http://localhost:8000/docs

| Method | Endpoint | Fungsi |
|---|---|---|
| POST | /api/v1/chat | Chat belajar dengan RAG, memory, verifikasi |
| POST | /api/v1/documents | Unggah materi (.pdf, .pptx, .txt, .md); bisa berkali-kali |
| GET | /api/v1/documents | Daftar materi (bersama dan milik pengguna) |
| DELETE | /api/v1/documents/{doc} | Hapus materi milik sendiri |
| POST | /api/v1/summary | Ringkasan materi per topik |
| POST | /api/v1/plan | Rencana belajar |
| POST | /api/v1/roadmap | Roadmap belajar |
| POST | /api/v1/quiz | Membuat kuis |
| POST | /api/v1/quiz/{id}/answer | Menilai jawaban kuis |
| GET | /api/v1/schedule | Jadwal kuliah (tool read-only) |
| GET | /api/v1/sources/{id} | Metadata sumber yang dirujuk |
| GET | /api/v1/topics | Daftar topik materi |
| GET | /api/v1/health | Health check |
| GET | /api/v1/audit | Audit log (admin); `?format=csv` untuk unduhan |

Contoh:

```
POST /api/v1/chat
{"session_id": null, "message": "Jelaskan quicksort"}
```

Parameter `doc` (id materi aktif) tersedia pada `/chat`, `/summary`, dan `/quiz`. Kuis dari materi unggahan membutuhkan `ANTHROPIC_API_KEY`.
