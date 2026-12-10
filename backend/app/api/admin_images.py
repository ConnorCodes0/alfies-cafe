"""Admin route: upload a menu item's image (FR18, UC-12/13, NFR7).

A separate router because the main admin router only accepts JSON writes
(``require_json_write``). This route has its own CSRF check (``require_image_upload``),
run after authentication (401) and authorisation (403, ``menu.update``).

The multipart body is parsed inside the handler, after those checks: FastAPI would parse
an ``UploadFile`` parameter before running any dependency, letting anyone without a
session make the server receive a whole upload. Thin handler: ``MenuImageService`` does
the validation, storage and database update.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from app.api.deps import MenuImageServiceDep, require_image_upload, require_permission
from app.models import AdminAction, Manager
from app.schemas.admin import AdminMenuItemOut
from app.schemas.common import ErrorResponse
from app.services.errors import UploadRequired

router = APIRouter(prefix="/api/admin", tags=["admin"])

FILE_FIELD = "file"

CanUpdate = Annotated[Manager, Depends(require_permission(AdminAction.MENU_UPDATE))]


@router.post(
    "/menu-items/{item_id}/image",
    response_model=AdminMenuItemOut,
    responses={
        400: {"model": ErrorResponse, "description": "invalid_image (damaged or too many pixels)"},
        401: {"model": ErrorResponse, "description": "auth_required"},
        403: {"model": ErrorResponse, "description": "forbidden / origin_not_allowed"},
        404: {"model": ErrorResponse, "description": "item_not_found"},
        413: {"model": ErrorResponse, "description": "image_too_large"},
        415: {"model": ErrorResponse, "description": "unsupported_image_type / upload_required"},
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": [FILE_FIELD],
                        "properties": {FILE_FIELD: {"type": "string", "format": "binary"}},
                    }
                }
            },
        }
    },
)
async def upload_menu_item_image(
    item_id: int,
    request: Request,
    _manager: CanUpdate,
    _upload: Annotated[None, Depends(require_image_upload)],
    images: MenuImageServiceDep,
) -> AdminMenuItemOut:
    """Send the file as multipart field ``file`` with ``X-Requested-With: XMLHttpRequest``.
    JPEG, PNG or WebP up to ``MAX_UPLOAD_MB``. Replaces the item's ``image_url``."""
    async with request.form(max_files=1, max_fields=1) as form:
        upload = form.get(FILE_FIELD)  # Starlette's UploadFile (FastAPI's is a subclass)
        if not isinstance(upload, UploadFile):
            raise UploadRequired("Choose an image file to upload.")
        # The service (Pillow, database) is blocking work: keep it off the event loop.
        item = await run_in_threadpool(images.replace_image, item_id, upload.file)
    return AdminMenuItemOut.from_model(item)
