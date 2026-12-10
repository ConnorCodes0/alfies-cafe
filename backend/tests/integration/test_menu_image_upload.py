"""Menu item image upload (FR18, UC-12/13, NFR7, UK GDPR NFR12 for photo metadata).

Images are generated with Pillow here (no binary fixtures), and every test stores into a
temporary folder: ``get_image_storage`` and the ``/media`` mount are pointed at
``tmp_path``, so nothing is written to the real ``backend/uploads``.
"""

import io
import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from PIL import ExifTags, Image
from sqlalchemy.orm import Session
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

from app.api.deps import get_image_storage, get_menu_image_service
from app.data.repositories import ManagerRepository
from app.integrations.storage import LocalImageStorage
from app.main import app
from app.models import Manager, Menu, MenuItem
from app.services.errors import ImageTooLarge
from app.services.menu import PLACEHOLDER_IMAGE_URL
from app.services.menu_images import MenuImageService, process_image, read_limited
from tests.integration.factories import first_or_new_menu, make_item

PASSWORD = "correct horse battery staple"
UPLOAD_HEADERS = {"X-Requested-With": "XMLHttpRequest"}
STORED_URL = re.compile(r"/media/menu/[0-9a-f]{32}\.(jpg|png|webp)")


# --- Fixtures ----------------------------------------------------------------------------


class SpyStorage(LocalImageStorage):
    """Local storage that records every delete it is asked to do."""

    def __init__(self, root: Path) -> None:
        super().__init__(root, "/media")
        self.delete_calls: list[str] = []

    def delete(self, url: str) -> bool:
        self.delete_calls.append(url)
        return super().delete(url)


@pytest.fixture
def storage(tmp_path: Path) -> Iterator[SpyStorage]:
    """Temporary upload folder for the upload service and for the /media mount."""
    spy = SpyStorage(tmp_path / "uploads")
    app.dependency_overrides[get_image_storage] = lambda: spy
    mount = next(r for r in app.routes if isinstance(r, Mount) and r.name == "media")
    original = (mount.app, getattr(mount, "_base_app", None))
    served = StaticFiles(directory=spy.root, check_dir=False)
    mount.app = served
    if original[1] is not None:
        mount._base_app = served
    yield spy
    mount.app = original[0]
    if original[1] is not None:
        mount._base_app = original[1]


@pytest.fixture
def manager(db: Session) -> Manager:
    return ManagerRepository(db).add("image-manager", PasswordHasher().hash(PASSWORD))


@pytest.fixture
def logged_in(api: TestClient, manager: Manager, storage: SpyStorage) -> TestClient:
    response = api.post(
        "/api/admin/login", json={"username": manager.username, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return api


@pytest.fixture
def menu(db: Session) -> Menu:
    return first_or_new_menu(db)


@pytest.fixture
def item(db: Session, menu: Menu) -> MenuItem:
    return make_item(db, menu, name="Upload Test Latte")


def image_bytes(fmt: str = "PNG", size: tuple[int, int] = (64, 48), **save: object) -> bytes:
    mode = "RGBA" if fmt in ("PNG", "WEBP") else "RGB"
    image = Image.new(mode, size, (180, 120, 60, 255) if mode == "RGBA" else (180, 120, 60))
    out = io.BytesIO()
    image.save(out, fmt, **save)
    return out.getvalue()


def gps_jpeg() -> bytes:
    """A JPEG with camera make, GPS position and a 90° rotation in its EXIF block."""
    exif = Image.Exif()
    exif[ExifTags.Base.Make] = "PhoneCam"
    exif[ExifTags.Base.Orientation] = 6  # stored sideways; shown rotated 90° clockwise
    gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
    gps[ExifTags.GPS.GPSLatitudeRef] = "N"
    gps[ExifTags.GPS.GPSLatitude] = (51.0, 30.0, 0.0)
    gps[ExifTags.GPS.GPSLongitudeRef] = "W"
    gps[ExifTags.GPS.GPSLongitude] = (0.0, 7.0, 0.0)
    return image_bytes("JPEG", (80, 40), exif=exif.tobytes())


def upload(
    client: TestClient,
    item_id: int,
    data: bytes,
    filename: str = "photo.png",
    content_type: str = "image/png",
    headers: dict[str, str] | None = None,
):  # type: ignore[no-untyped-def]
    return client.post(
        f"/api/admin/menu-items/{item_id}/image",
        files={"file": (filename, data, content_type)},
        headers=UPLOAD_HEADERS if headers is None else headers,
    )


def code(response) -> str:  # type: ignore[no-untyped-def]
    return response.json()["detail"]["code"]


def stored_files(storage: SpyStorage) -> list[Path]:
    return sorted(p for p in storage.root.rglob("*") if p.is_file())


# --- Valid uploads ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fmt", "content_type", "extension"),
    [("PNG", "image/png", "png"), ("JPEG", "image/jpeg", "jpg"), ("WEBP", "image/webp", "webp")],
)
def test_fr18_upload_valid_image_updates_item_and_is_served(
    logged_in: TestClient,
    item: MenuItem,
    db: Session,
    storage: SpyStorage,
    fmt: str,
    content_type: str,
    extension: str,
) -> None:
    response = upload(logged_in, item.item_id, image_bytes(fmt), f"x.{extension}", content_type)
    assert response.status_code == 200, response.text
    url = response.json()["image_url"]
    assert STORED_URL.fullmatch(url) and url.endswith(f".{extension}")
    db.refresh(item)
    assert item.image_url == url
    assert len(stored_files(storage)) == 1

    served = logged_in.get(url)
    assert served.status_code == 200
    assert served.headers["content-type"] == content_type
    assert Image.open(io.BytesIO(served.content)).format == fmt
    # Customers see the new image too (FR5).
    assert logged_in.get(f"/api/menu/items/{item.item_id}").json()["image_url"] == url


def test_fr18_upload_detects_real_format_not_extension_or_header(
    logged_in: TestClient, item: MenuItem
) -> None:
    """A WebP sent as 'photo.png' with Content-Type image/png is stored as .webp."""
    response = upload(logged_in, item.item_id, image_bytes("WEBP"), "photo.png", "image/png")
    assert response.status_code == 200
    assert response.json()["image_url"].endswith(".webp")


def test_fr18_large_image_resized_to_max_width(logged_in: TestClient, item: MenuItem) -> None:
    response = upload(logged_in, item.item_id, image_bytes("JPEG", (2400, 1600)), "big.jpg")
    assert response.status_code == 200
    stored = Image.open(io.BytesIO(logged_in.get(response.json()["image_url"]).content))
    assert stored.size == (1200, 800)


def test_fr18_add_item_without_image_url_gets_placeholder(logged_in: TestClient) -> None:
    """The Add page creates the item first, then uploads its photo."""
    body = {"name": "Scone", "description": "Fruit scone.", "price": "2.50", "category": "lunch"}
    response = logged_in.post("/api/admin/menu-items", json=body)
    assert response.status_code == 201, response.text
    created = response.json()
    assert created["image_url"] == PLACEHOLDER_IMAGE_URL
    uploaded = upload(logged_in, created["item_id"], image_bytes())
    assert uploaded.status_code == 200
    assert STORED_URL.fullmatch(uploaded.json()["image_url"])


# --- Rejected uploads --------------------------------------------------------------------


def test_fr18_too_large_file_rejected_with_413(
    logged_in: TestClient, item: MenuItem, db: Session, storage: SpyStorage
) -> None:
    """The service stops reading once the file passes the limit (here 2 KB)."""
    app.dependency_overrides[get_menu_image_service] = lambda: MenuImageService(
        db, storage, max_bytes=2048, max_width=1200
    )
    noisy = Image.effect_noise((200, 200), 64).convert("RGB")
    out = io.BytesIO()
    noisy.save(out, "PNG")
    response = upload(logged_in, item.item_id, out.getvalue())
    assert response.status_code == 413
    assert code(response) == "image_too_large"
    assert stored_files(storage) == []
    db.refresh(item)
    assert item.image_url == "/images/menu/test.jpg"


def test_fr18_declared_content_length_over_limit_rejected_before_reading(
    logged_in: TestClient, item: MenuItem, storage: SpyStorage
) -> None:
    """Over MAX_UPLOAD_MB (default 5 MB): refused from the header alone."""
    response = upload(logged_in, item.item_id, b"\0" * (6 * 1024 * 1024))
    assert response.status_code == 413
    assert code(response) == "image_too_large"
    assert stored_files(storage) == []


def test_fr18_read_limited_never_reads_past_limit() -> None:
    class Endless(io.RawIOBase):
        read_total = 0

        def read(self, size: int = -1) -> bytes:
            self.read_total += size
            return b"x" * size

    stream = Endless()
    with pytest.raises(ImageTooLarge):
        read_limited(stream, 100_000)  # type: ignore[arg-type]
    assert stream.read_total <= 100_000 + 64 * 1024


@pytest.mark.parametrize(
    ("data", "filename", "content_type"),
    [
        (b"just some text, not an image\n" * 10, "notes.png", "image/png"),
        (
            b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
            "logo.svg",
            "image/svg+xml",
        ),
        (b'<svg xmlns="http://www.w3.org/2000/svg"/>', "logo.png", "image/png"),
        (image_bytes("GIF"), "anim.gif", "image/gif"),
        (image_bytes("BMP"), "pic.jpg", "image/jpeg"),
    ],
    ids=["text-renamed-png", "svg", "svg-renamed-png", "gif", "bmp-renamed-jpg"],
)
def test_fr18_non_jpeg_png_webp_rejected_with_415(
    logged_in: TestClient,
    item: MenuItem,
    storage: SpyStorage,
    data: bytes,
    filename: str,
    content_type: str,
) -> None:
    response = upload(logged_in, item.item_id, data, filename, content_type)
    assert response.status_code == 415
    assert code(response) == "unsupported_image_type"
    assert stored_files(storage) == []


def test_fr18_damaged_image_rejected_with_400(
    logged_in: TestClient, item: MenuItem, storage: SpyStorage
) -> None:
    truncated = image_bytes("PNG", (300, 300))[:200]
    response = upload(logged_in, item.item_id, truncated)
    assert response.status_code == 400
    assert code(response) == "invalid_image"
    assert stored_files(storage) == []


def test_fr18_empty_file_and_missing_file_rejected(logged_in: TestClient, item: MenuItem) -> None:
    assert code(upload(logged_in, item.item_id, b"")) == "invalid_image"
    no_file = logged_in.post(
        f"/api/admin/menu-items/{item.item_id}/image",
        data={"other": "x"},
        files={"not_file": ("a.png", image_bytes(), "image/png")},
        headers=UPLOAD_HEADERS,
    )
    assert no_file.status_code in (400, 415)


def test_fr18_filename_with_path_traversal_does_not_affect_stored_path(
    logged_in: TestClient, item: MenuItem, storage: SpyStorage, tmp_path: Path
) -> None:
    for name in ("../../evil.png", "..\\..\\evil.png", "/etc/passwd", "a/../../b.png"):
        response = upload(logged_in, item.item_id, image_bytes(), name)
        assert response.status_code == 200
        assert STORED_URL.fullmatch(response.json()["image_url"])
    files = list(tmp_path.rglob("*"))
    assert all("evil" not in p.name and "passwd" not in p.name for p in files)
    assert all(p.parent == storage.root / "menu" for p in stored_files(storage))


def test_fr18_storage_refuses_urls_it_did_not_create(tmp_path: Path) -> None:
    local = LocalImageStorage(tmp_path, "/media")
    (tmp_path / "secret.txt").write_text("keep")
    for url in (
        "/media/menu/../secret.txt",
        "/media/menu/..%2Fsecret.txt",
        "/media/secret.txt",
        "https://example.com/media/menu/" + "a" * 32 + ".png",
        PLACEHOLDER_IMAGE_URL,
    ):
        assert not local.owns(url)
        assert local.delete(url) is False
    assert (tmp_path / "secret.txt").exists()


# --- Authentication, authorisation and CSRF (NFR7) ---------------------------------------


def test_nfr7_upload_without_session_rejected(
    api: TestClient, item: MenuItem, storage: SpyStorage
) -> None:
    response = upload(api, item.item_id, image_bytes())
    assert response.status_code == 401
    assert code(response) == "auth_required"
    assert stored_files(storage) == []


def test_nfr7_upload_needs_multipart_and_requested_with_header(
    logged_in: TestClient, item: MenuItem, storage: SpyStorage
) -> None:
    """A cross-site HTML form can post multipart, but can't add X-Requested-With."""
    no_header = upload(logged_in, item.item_id, image_bytes(), headers={})
    assert no_header.status_code == 415
    assert code(no_header) == "upload_required"
    as_json = logged_in.post(
        f"/api/admin/menu-items/{item.item_id}/image", json={}, headers=UPLOAD_HEADERS
    )
    assert as_json.status_code == 415
    other_origin = upload(
        logged_in,
        item.item_id,
        image_bytes(),
        headers={**UPLOAD_HEADERS, "Origin": "https://evil.example"},
    )
    assert other_origin.status_code == 403
    assert code(other_origin) == "origin_not_allowed"
    assert stored_files(storage) == []


def test_fr18_upload_for_unknown_item_404(logged_in: TestClient, storage: SpyStorage) -> None:
    response = upload(logged_in, 999_999_999, image_bytes())
    assert response.status_code == 404
    assert code(response) == "item_not_found"
    assert stored_files(storage) == []


# --- Replacing images: no orphans, no broken URLs ----------------------------------------


def test_fr18_replacing_uploaded_image_deletes_old_file(
    logged_in: TestClient, item: MenuItem, storage: SpyStorage
) -> None:
    first = upload(logged_in, item.item_id, image_bytes()).json()["image_url"]
    second = upload(logged_in, item.item_id, image_bytes("JPEG"), "b.jpg").json()["image_url"]
    assert first != second
    assert logged_in.get(first).status_code == 404
    assert logged_in.get(second).status_code == 200
    assert len(stored_files(storage)) == 1


def test_fr18_replacing_external_url_never_deletes_it(
    logged_in: TestClient, item: MenuItem, db: Session, storage: SpyStorage
) -> None:
    item.image_url = "https://images.example.com/latte.jpg"
    db.flush()
    assert upload(logged_in, item.item_id, image_bytes()).status_code == 200
    assert storage.delete_calls == []


def test_fr18_patch_to_url_deletes_uploaded_file(
    logged_in: TestClient, item: MenuItem, storage: SpyStorage
) -> None:
    uploaded = upload(logged_in, item.item_id, image_bytes()).json()["image_url"]
    response = logged_in.patch(
        f"/api/admin/menu-items/{item.item_id}",
        json={"image_url": "https://images.example.com/new.jpg"},
    )
    assert response.status_code == 200
    assert stored_files(storage) == []
    assert storage.delete_calls == [uploaded]


def test_fr18_shared_uploaded_file_kept_while_another_item_uses_it(
    logged_in: TestClient, item: MenuItem, menu: Menu, db: Session, storage: SpyStorage
) -> None:
    url = upload(logged_in, item.item_id, image_bytes()).json()["image_url"]
    other = make_item(db, menu, name="Upload Test Mocha")
    other.image_url = url
    db.flush()
    upload(logged_in, item.item_id, image_bytes("WEBP"))
    assert logged_in.get(url).status_code == 200  # still used by the other item


def test_fr18_failed_database_update_removes_new_file_and_keeps_old_url(
    item: MenuItem, db: Session, storage: SpyStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    db.commit()  # keep the item itself out of the rollback below
    service = MenuImageService(db, storage, max_bytes=5 * 1024 * 1024, max_width=1200)

    def broken_commit() -> None:
        raise RuntimeError("database went away")

    monkeypatch.setattr(db, "commit", broken_commit)
    with pytest.raises(RuntimeError):
        service.replace_image(item.item_id, io.BytesIO(image_bytes()))
    assert stored_files(storage) == []
    monkeypatch.undo()
    db.refresh(item)
    assert item.image_url == "/images/menu/test.jpg"


# --- Privacy: metadata removed (NFR12) ---------------------------------------------------


def test_nfr12_exif_and_gps_removed_and_orientation_applied(
    logged_in: TestClient, item: MenuItem
) -> None:
    original = gps_jpeg()
    assert Image.open(io.BytesIO(original)).getexif().get_ifd(ExifTags.IFD.GPSInfo)

    response = upload(logged_in, item.item_id, original, "IMG_0001.jpg", "image/jpeg")
    assert response.status_code == 200
    stored_bytes = logged_in.get(response.json()["image_url"]).content
    stored = Image.open(io.BytesIO(stored_bytes))
    assert dict(stored.getexif()) == {}
    assert "exif" not in stored.info
    assert b"Exif" not in stored_bytes and b"PhoneCam" not in stored_bytes
    assert stored.size == (40, 80)  # rotated upright before the EXIF was dropped


def test_nfr12_png_text_metadata_removed() -> None:
    from PIL.PngImagePlugin import PngInfo

    info = PngInfo()
    info.add_text("Comment", "taken at 1 High Street")
    out = io.BytesIO()
    Image.new("RGB", (10, 10)).save(out, "PNG", pnginfo=info)
    clean, extension = process_image(out.getvalue(), 1200)
    assert extension == "png"
    assert b"High Street" not in clean
