"""Audit log: mencatat setiap langkah penting agen."""
import json
import threading
from datetime import datetime


class AuditLog:
    def __init__(self, path=None):
        self.path = path
        self._events: list[dict] = []
        self._lock = threading.Lock()

    def record(self, event_type: str, detail: str, actor: str = "anon", session_id=None) -> None:
        ev = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "event_type": event_type,
            "actor": actor,
            "session_id": session_id,
            "detail": detail,
        }
        with self._lock:
            self._events.append(ev)
            if self.path:
                try:
                    with open(self.path, "a", encoding="utf-8") as f:
                        f.write(json.dumps(ev, ensure_ascii=False) + "\n")
                except OSError:
                    pass

    def events(self) -> list[dict]:
        with self._lock:
            return list(reversed(self._events))
