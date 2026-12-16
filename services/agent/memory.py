"""Memory sesi (in-memory). Pada produksi disimpan di tabel sessions/messages."""
import uuid
from dataclasses import dataclass, field


@dataclass
class Session:
    session_id: str
    history: list = field(default_factory=list)  # [(peran, teks)]
    last_query: str | None = None
    shown: set = field(default_factory=set)


class SessionStore:
    def __init__(self):
        self._s: dict[str, Session] = {}

    def get(self, session_id: str | None) -> Session:
        sid = session_id or uuid.uuid4().hex[:8]
        if sid not in self._s:
            self._s[sid] = Session(sid)
        return self._s[sid]
