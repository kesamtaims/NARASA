from services.tools.registry import ToolRegistry, ToolSpec
from services.tools.schedule import get_schedule


def build_registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(ToolSpec("get_schedule", "Membaca jadwal kuliah (read-only)", get_schedule, params={"day"}))
    return reg
