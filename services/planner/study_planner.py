"""Study Planner (FR-03): membagi topik ke hari-hari belajar (Bab 5.6)."""


def generate_study_plan(topics: list[str], days: int, minutes_per_day: int) -> list[dict]:
    if not topics or days < 1:
        raise ValueError("Minimal satu topik dan satu hari")
    plan = []
    for i in range(days):
        topic = topics[i % len(topics)]
        activity = "Baca modul" if i < len(topics) else "Latihan soal"
        plan.append({"hari": i + 1, "topik": topic, "aktivitas": activity,
                     "menit_belajar": round(minutes_per_day * 0.7),
                     "menit_ringkasan_sendiri": round(minutes_per_day * 0.3)})
    plan.append({"hari": "terakhir", "topik": "Semua topik", "aktivitas": "Simulasi ujian",
                 "menit_belajar": minutes_per_day, "menit_ringkasan_sendiri": 0})
    return plan
