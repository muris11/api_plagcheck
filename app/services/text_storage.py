import os
from typing import Optional

from app.config import get_settings

settings = get_settings()


def _inputs_dir() -> str:
    base = settings.uploads_path or "./storage/uploads"
    return os.path.join(base, "inputs")


def save_input_text(text: str, check_id_hex: str) -> str:
    """Save input text to disk and return file path."""
    directory = _inputs_dir()
    os.makedirs(directory, exist_ok=True)
    filename = f"{check_id_hex}.txt"
    path = os.path.join(directory, filename)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text or "")
    return path


def read_input_text(path: Optional[str]) -> Optional[str]:
    """Read input text from disk."""
    if not path:
        return None
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return None
