"""Tool jadwal kuliah (read-only, sumber contoh berupa file JSON)."""
import json
from datetime import datetime

from services.settings import RAW_DIR


def get_schedule(day: str | None = None) -> dict:
    path = RAW_DIR / "jadwal_kuliah.json"
    items = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    if day:
        items = [i for i in items if i["hari"].lower() == day.lower()]
    return {"source": "jadwal_kuliah.json (contoh, read-only)",
            "retrieved_at": datetime.now().isoformat(timespec="seconds"), "items": items}
