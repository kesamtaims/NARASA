"""Tool registry dengan allow-list, validasi argumen, dan pemeriksaan izin (Bab 3.1)."""
from dataclasses import dataclass, field
from typing import Callable


@dataclass
class ToolSpec:
    name: str
    description: str
    func: Callable
    allowed_roles: set = field(default_factory=lambda: {"mahasiswa", "dosen", "admin"})
    params: set = field(default_factory=set)


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def execute(self, name: str, role: str, **args):
        spec = self._tools.get(name)
        if spec is None:
            raise KeyError(f"Tool '{name}' tidak ada di allow-list")
        if role not in spec.allowed_roles:
            raise PermissionError(f"Peran '{role}' tidak boleh memakai tool '{name}'")
        extra = set(args) - spec.params
        if extra:
            raise ValueError(f"Argumen tidak valid: {sorted(extra)}")
        return spec.func(**args)
