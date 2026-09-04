import os

from app.config import settings


def _ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def save_bytes(subdir: str, filename: str, content: bytes) -> str:
    dir_path = os.path.join(settings.storage_path, subdir)
    _ensure_dir(dir_path)
    full_path = os.path.join(dir_path, filename)
    with open(full_path, "wb") as f:
        f.write(content)
    return full_path


def read_bytes(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def to_url(path: str) -> str:
    rel = os.path.relpath(path, settings.storage_path).replace(os.sep, "/")
    return f"/files/{rel}"
