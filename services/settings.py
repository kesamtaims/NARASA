"""Pengaturan bersama NARASA (dibaca dari environment / file .env)."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:  # python-dotenv opsional
    pass

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = Path(os.getenv("NARASA_RAW_DIR", ROOT / "data" / "raw"))
PROCESSED_DIR = Path(os.getenv("NARASA_PROCESSED_DIR", ROOT / "data" / "processed"))
WEB_DIR = ROOT / "apps" / "web"
SCORE_THRESHOLD = float(os.getenv("NARASA_SCORE_THRESHOLD", "0.3"))
MAX_RETRY = int(os.getenv("NARASA_MAX_RETRY", "1"))
MODEL = os.getenv("NARASA_MODEL", "claude-haiku-5-5")
AUDIT_FILE = os.getenv("NARASA_AUDIT_FILE")  # opsional
