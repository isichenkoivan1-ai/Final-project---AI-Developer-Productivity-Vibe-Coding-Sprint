from pathlib import Path
from datetime import datetime

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)
LOG_PATH = LOG_DIR / "dnd_session.log"

def log(message: str) -> None:
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(line + "\n")

def read_log() -> str:
    if not LOG_PATH.exists():
        return "Лог поки порожній."
    return LOG_PATH.read_text(encoding="utf-8")

def clear_log() -> None:
    LOG_PATH.write_text("", encoding="utf-8")
