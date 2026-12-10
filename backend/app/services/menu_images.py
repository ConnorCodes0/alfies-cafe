"""Menu item image upload (FR18, UC-12/13; extends Open question 16, which deferred it).

``MenuImageService.replace_image`` checks the actual file content with Pillow (only
JPEG, PNG and WebP; never the filename or the Content-Type header), re-encodes it (which
drops EXIF data such as GPS location, and shrinks very wide images), stores it through
the ``ImageStorage`` interface under a random name, then points the item's ``image_url``
at it. The order of those steps keeps the database and the files consistent:

1. Everything that can be rejected (unknown item, size, type, damaged file) is checked
   before anything is stored.
2. The new file is saved, then the row is committed. If the commit fails, the new file is
   deleted again, so there is no orphan and the old ``image_url`` still works.
3. Only after the commit is the old file deleted, and only if it was one of our uploads
   and no other item uses it. If that delete fails it is logged: a left-over file is
   harmless, a broken ``image_url`` would not be.
"""

import io
import logging
from typing import BinaryIO

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.data.repositories import MenuRepository
from app.integrations.storage import ImageStorage
from app.models import MenuItem
from app.services.errors import ImageTooLarge, InvalidImage, ItemNotFound, UnsupportedImageType
from app.services.menu import release_image_if_unused

logger = logging.getLogger(__name__)

# Pillow format name -> stored extension. Anything else (SVG, GIF, HEIC, text...) is refused.
EXTENSION_FOR_FORMAT = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
# Decompression-bomb guard: refuse anything over this many pixels before decoding it.
MAX_PIXELS = 40_000_000
READ_CHUNK_BYTES = 64 * 1024
JPEG_QUALITY = 85
WEBP_QUALITY = 85


def read_limited(stream: BinaryIO, max_bytes: int) -> bytes:
    """Read at most ``max_bytes``; stop as soon as the file is bigger (413), so an
    oversized upload is never held in memory in full."""
    chunks: list[bytes] = []
    total = 0
    while chunk := stream.read(READ_CHUNK_BYTES):
        total += len(chunk)
        if total > max_bytes:
            raise ImageTooLarge(too_large_message(max_bytes))
        chunks.append(chunk)
    if total == 0:
        raise InvalidImage("The file is empty. Please choose an image.")
    return b"".join(chunks)


def too_large_message(max_bytes: int) -> str:
    return f"That image is too large. The limit is {max_bytes // (1024 * 1024)} MB."


def process_image(data: bytes, max_width: int) -> tuple[bytes, str]:
    """Return ``(clean_bytes, extension)``: the image decoded and saved again from its
    pixels only, so no metadata (EXIF, GPS, comments, XMP) survives."""
    try:
        with Image.open(io.BytesIO(data)) as probe:
            image_format = probe.format or ""
            if image_format not in EXTENSION_FOR_FORMAT:
                raise UnsupportedImageType()
            width, height = probe.size
            if width < 1 or height < 1 or width * height > MAX_PIXELS:
                raise InvalidImage("That image's dimensions are too large to process.")
            probe.verify()  # structure / checksum check; the image can't be used after it
        with Image.open(io.BytesIO(data), formats=[image_format]) as source:
            source.load()  # first frame only, for animated PNG / WebP
            image = ImageOps.exif_transpose(source)  # keep photos upright once EXIF is gone
            image = _web_mode(image, image_format)
            if image.width > max_width:
                new_height = max(1, round(image.height * max_width / image.width))
                image = image.resize((max_width, new_height), Image.Resampling.LANCZOS)
            # A brand-new image from the raw pixels carries no ``info`` (EXIF, XMP, text).
            clean = Image.frombytes(image.mode, image.size, image.tobytes())
            return _encode(clean, image_format), EXTENSION_FOR_FORMAT[image_format]
    except UnidentifiedImageError as exc:
        raise UnsupportedImageType() from exc
    except Image.DecompressionBombError as exc:
        raise InvalidImage("That image's dimensions are too large to process.") from exc
    except (OSError, SyntaxError, ValueError, EOFError) as exc:
        raise InvalidImage() from exc


def _web_mode(image: Image.Image, image_format: str) -> Image.Image:
    """JPEG can't hold transparency; PNG/WebP keep it. Palette, CMYK and 16-bit images
    become plain RGB(A) so they display the same in every browser."""
    has_alpha = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
    if image_format == "JPEG" or not has_alpha:
        return image if image.mode in ("RGB", "L") else image.convert("RGB")
    return image if image.mode == "RGBA" else image.convert("RGBA")


def _encode(image: Image.Image, image_format: str) -> bytes:
    out = io.BytesIO()
    if image_format == "JPEG":
        image.save(out, "JPEG", quality=JPEG_QUALITY, optimize=True)
    elif image_format == "PNG":
        image.save(out, "PNG", optimize=True)
    else:
        image.save(out, "WEBP", quality=WEBP_QUALITY)
    return out.getvalue()


class MenuImageService:
    def __init__(
        self, db: Session, storage: ImageStorage, *, max_bytes: int, max_width: int
    ) -> None:
        self.db = db
        self.menus = MenuRepository(db)
        self.storage = storage
        self.max_bytes = max_bytes
        self.max_width = max_width

    def replace_image(self, item_id: int, upload: BinaryIO) -> MenuItem:
        """Validate and store an uploaded image, then make it the item's image."""
        item = self.menus.get_item(item_id)
        if item is None:
            raise ItemNotFound()
        data = read_limited(upload, self.max_bytes)
        clean, extension = process_image(data, self.max_width)

        old_url = item.image_url
        new_url = self.storage.save(clean, extension)
        try:
            self.menus.update_item(item, image_url=new_url)
            self.db.commit()
        except BaseException:
            self.db.rollback()
            self.storage.delete(new_url)
            raise
        release_image_if_unused(self.db, self.storage, old_url)
        return item
