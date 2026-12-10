"""Menu image storage adapters (FR18). Only local disk exists today."""

from app.integrations.storage.base import ALLOWED_EXTENSIONS, ImageStorage
from app.integrations.storage.local import LocalImageStorage

__all__ = ["ALLOWED_EXTENSIONS", "ImageStorage", "LocalImageStorage"]
