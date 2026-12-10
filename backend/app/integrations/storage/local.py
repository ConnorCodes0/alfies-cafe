"""Local-disk ``ImageStorage``: files under ``UPLOAD_DIR/menu/``, served by the
``StaticFiles`` mount at ``MEDIA_URL_PREFIX`` (``app/main.py``).

Path traversal can't happen: names are generated here (``uuid4().hex`` + an allowed
extension), and ``owns``/``delete`` only accept URLs that match that exact pattern, so a
stored ``image_url`` such as ``/media/menu/../../app.py`` is never treated as ours.
"""

import os
import re
import uuid
from pathlib import Path

from app.integrations.storage.base import ALLOWED_EXTENSIONS

MENU_FOLDER = "menu"
_NAME = re.compile(r"[0-9a-f]{32}\.(?:" + "|".join(sorted(ALLOWED_EXTENSIONS)) + r")")


class LocalImageStorage:
    def __init__(self, root: Path | str, url_prefix: str = "/media") -> None:
        self.root = Path(root).resolve()
        self.folder = self.root / MENU_FOLDER
        self.url_base = f"{url_prefix.rstrip('/')}/{MENU_FOLDER}/"

    def save(self, data: bytes, extension: str) -> str:
        if extension not in ALLOWED_EXTENSIONS:
            raise ValueError(f"Unsupported image extension {extension!r}")
        self.folder.mkdir(parents=True, exist_ok=True)
        name = f"{uuid.uuid4().hex}.{extension}"
        final = self.folder / name
        # Write to a temporary name, then rename, so a half-written file is never served.
        partial = self.folder / f".{name}.part"
        try:
            partial.write_bytes(data)
            os.replace(partial, final)
        except BaseException:
            partial.unlink(missing_ok=True)
            raise
        return self.url_base + name

    def _path_for(self, url: str) -> Path | None:
        if not url.startswith(self.url_base):
            return None
        name = url[len(self.url_base) :]
        if not _NAME.fullmatch(name):
            return None
        return self.folder / name

    def owns(self, url: str) -> bool:
        return self._path_for(url) is not None

    def delete(self, url: str) -> bool:
        path = self._path_for(url)
        if path is None:
            return False
        path.unlink(missing_ok=True)
        return True
