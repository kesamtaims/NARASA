"""Learning Roadmap (FR-06). Memakai LLM bila tersedia, jika tidak memakai kerangka umum."""
from services.agent import prompts


def _valid(item) -> bool:
    return isinstance(item, dict) and item.get("judul") and isinstance(item.get("topik", []), list)


def build_roadmap(goal: str, level: str, llm) -> dict:
    if llm is not None and llm.available:
        data = llm.complete_json(prompts.roadmap_prompt(goal, level))
        if isinstance(data, list) and data and all(_valid(x) for x in data):
            return {"mode": "llm", "stages": data}
    stages = [
        {"tahap": 1, "judul": "Dasar-dasar", "topik": [f"Konsep dasar {goal}"], "durasi": "1-2 minggu",
         "latihan": "Rangkum konsep dengan kata sendiri", "cari": [f"pengantar {goal}"]},
        {"tahap": 2, "judul": "Konsep inti", "topik": [f"Prinsip utama {goal}"], "durasi": "2-3 minggu",
         "latihan": "Kerjakan soal latihan per konsep", "cari": [f"{goal} tutorial"]},
        {"tahap": 3, "judul": "Penerapan", "topik": [f"Studi kasus {goal}"], "durasi": "2 minggu",
         "latihan": "Selesaikan satu studi kasus kecil", "cari": [f"contoh kasus {goal}"]},
        {"tahap": 4, "judul": "Proyek akhir", "topik": ["Integrasi semua materi"], "durasi": "2 minggu",
         "latihan": "Buat proyek mini dan presentasikan", "cari": [f"proyek {goal}"]},
    ]
    return {"mode": "template", "stages": stages}
