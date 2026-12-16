"""Quiz Generator (FR-04): soal dari LLM bila tersedia, jika tidak dari bank soal contoh."""
import random
import uuid

from services.agent import prompts
from services.rag.retriever import spread


class LLMRequired(Exception):
    """Kuis dari materi unggahan membutuhkan Claude."""


class QuizFailed(Exception):
    """Claude belum berhasil membuat soal yang valid."""

BANK = [
    {"topic": "Algoritma", "q": "Berapa kompleksitas rata-rata quicksort?",
     "o": ["O(n)", "O(n log n)", "O(n²)", "O(log n)"], "a": 1,
     "w": "Partisi rekursif pada data yang terus mengecil menghasilkan O(n log n)."},
    {"topic": "Algoritma", "q": "Kapan quicksort mencapai kasus terburuk O(n²)?",
     "o": ["Data sudah acak", "Pivot selalu elemen terkecil atau terbesar", "Data sedikit", "Pivot dipilih di tengah"],
     "a": 1, "w": "Pivot ekstrem membuat pembagian sangat tidak seimbang."},
    {"topic": "Basis Data", "q": "Apa tujuan utama normalisasi?",
     "o": ["Mempercepat internet", "Mengurangi duplikasi dan anomali data", "Menambah jumlah tabel", "Mengenkripsi data"],
     "a": 1, "w": "Normalisasi menata tabel agar data tidak berulang dan bebas anomali."},
    {"topic": "Basis Data", "q": "Syarat bentuk normal pertama (1NF) adalah...",
     "o": ["Tidak ada ketergantungan transitif", "Setiap kolom bernilai atomik",
           "Semua tabel punya foreign key", "Data terenkripsi"], "a": 1,
     "w": "1NF mewajibkan kolom atomik tanpa kelompok data berulang."},
    {"topic": "Jaringan Komputer", "q": "Berapa jumlah lapisan pada model OSI?",
     "o": ["4", "5", "7", "9"], "a": 2, "w": "OSI memiliki 7 lapisan, dari Physical sampai Application."},
    {"topic": "Jaringan Komputer", "q": "Protokol mana yang menjamin data sampai utuh?",
     "o": ["UDP", "TCP", "ICMP", "ARP"], "a": 1,
     "w": "TCP connection-oriented dan andal, sedangkan UDP tidak menjamin."},
]


def _valid(x) -> bool:
    return (isinstance(x, dict) and x.get("q") and isinstance(x.get("o"), list) and len(x["o"]) == 4
            and isinstance(x.get("a"), int) and 0 <= x["a"] < 4)


class QuizService:
    def __init__(self, retriever, llm):
        self.retriever, self.llm = retriever, llm
        self._quizzes: dict[str, dict] = {}

    def create(self, topic: str = "all", level: str = "sedang", count: int = 5, owner: str = "", doc=None) -> dict:
        topic_n = None if topic.lower() == "all" else topic.lower()
        pool = self.retriever.visible(owner)
        if doc:
            pool = [c for c in pool if c.doc == doc]
            if not pool:
                raise KeyError("Materi tidak ditemukan")
        elif topic_n:
            pool = [c for c in pool if c.topic.lower() == topic_n]
        scoped = bool(doc) or bool(topic_n and pool and all(c.owner for c in pool))  # materi unggahan sendiri
        label = pool[0].topic if scoped else (topic if topic_n else "Campuran")
        have_llm = self.llm is not None and self.llm.available
        if scoped and not have_llm:
            raise LLMRequired("Kuis dari materi yang diunggah membutuhkan API key Claude. "
                              "Isi ANTHROPIC_API_KEY di file .env, lalu jalankan ulang server.")
        questions, mode = [], "bank"
        if have_llm and pool:
            sample = spread(pool, 14)  # sampel tersebar agar mewakili seluruh dokumen
            data = self.llm.complete_json(prompts.quiz_prompt("\n".join(c.text for c in sample), level, count))
            if isinstance(data, list):
                questions = [{**x, "topic": label} for x in data if _valid(x)][:count]
                mode = "llm"
        if not questions:
            if scoped:
                raise QuizFailed("Claude belum berhasil menyusun soal yang valid. Coba buat kuis lagi.")
            bank = [q for q in BANK if topic_n is None or q["topic"].lower() == topic_n]
            questions = random.sample(bank, min(count, len(bank)))
            mode = "bank"
        qid = uuid.uuid4().hex[:8]
        self._quizzes[qid] = {"questions": questions, "mode": mode}
        public = [{"no": i + 1, "q": q["q"], "o": q["o"], "topic": q["topic"]} for i, q in enumerate(questions)]
        return {"quiz_id": qid, "mode": mode, "questions": public}

    def grade(self, quiz_id: str, answers: list[int]) -> dict:
        quiz = self._quizzes.get(quiz_id)
        if quiz is None:
            raise KeyError("Kuis tidak ditemukan")
        score, detail, weak, per = 0, [], set(), {}
        for i, q in enumerate(quiz["questions"]):
            chosen = answers[i] if i < len(answers) else None
            ok = chosen == q["a"]
            score += ok
            t = per.setdefault(q["topic"], {"benar": 0, "total": 0})
            t["total"] += 1
            t["benar"] += int(ok)
            if not ok:
                weak.add(q["topic"])
            detail.append({"no": i + 1, "benar": ok, "jawaban_benar": q["a"], "pembahasan": q["w"]})
        return {"skor": score, "total": len(quiz["questions"]), "detail": detail,
                "topik_perlu_diulang": sorted(weak), "per_topik": per}
