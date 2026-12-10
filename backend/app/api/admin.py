"""Admin routes: login and menu management (FR18, FR19, NFR7, UC-11 to UC-14).

Thin handlers. Authentication (401) and per-action authorisation (403) come from the
``require_permission`` dependency (``AuthService``, diagrams/09); menu rules come from
``MenuManagementService``. Every write must be JSON (``require_json_write``, CSRF).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.deps import (
    ADMIN_COOKIE,
    ADMIN_COOKIE_PATH,
    AdminCookie,
    AuthServiceDep,
    CurrentManager,
    DbSession,
    ImageStorageDep,
    require_json_write,
    require_permission,
)
from app.core.config import get_settings
from app.models import AdminAction, Manager
from app.schemas.admin import (
    AdminMenuItemList,
    AdminMenuItemOut,
    DeleteConfirm,
    DeleteRequestOut,
    LoginRequest,
    LoginResponse,
    ManagerOut,
    MenuItemCreate,
    MenuItemUpdate,
    category_options,
)
from app.schemas.common import ErrorResponse
from app.services.menu import MenuManagementService

router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_json_write)],
    responses={
        401: {"model": ErrorResponse, "description": "auth_required"},
        403: {"model": ErrorResponse, "description": "forbidden / origin_not_allowed"},
        415: {"model": ErrorResponse, "description": "json_required"},
    },
)


def _can(action: AdminAction) -> type[Manager]:
    return Annotated[Manager, Depends(require_permission(action))]  # type: ignore[return-value]


CanView = _can(AdminAction.MENU_VIEW)
CanAdd = _can(AdminAction.MENU_ADD)
CanUpdate = _can(AdminAction.MENU_UPDATE)
CanDisable = _can(AdminAction.MENU_DISABLE)
CanDelete = _can(AdminAction.MENU_DELETE)


# --- UC-11: log in / out ------------------------------------------------------------


@router.post(
    "/login",
    response_model=LoginResponse,
    responses={429: {"model": ErrorResponse, "description": "too_many_attempts"}},
)
def login(
    body: LoginRequest, request: Request, response: Response, auth: AuthServiceDep
) -> LoginResponse:
    """Authenticate (check 1). Sets the HttpOnly ``alfies_admin`` session cookie."""
    client_ip = request.client.host if request.client else "unknown"
    result = auth.login(body.username, body.password, client_ip)
    settings = get_settings()
    response.set_cookie(
        key=ADMIN_COOKIE,
        value=result.token,
        max_age=settings.admin_session_hours * 3600,
        path=ADMIN_COOKIE_PATH,
        httponly=True,
        samesite="strict",
        secure=settings.environment != "development",
    )
    return LoginResponse(
        manager=ManagerOut.from_model(result.manager), expires_at=result.expires_at
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, auth: AuthServiceDep, admin_token: AdminCookie = None) -> None:
    """End the session: the row is deleted, so the old cookie can't be reused."""
    auth.logout(admin_token)
    response.delete_cookie(ADMIN_COOKIE, path=ADMIN_COOKIE_PATH)


@router.get("/me", response_model=ManagerOut)
def me(manager: CurrentManager) -> ManagerOut:
    return ManagerOut.from_model(manager)


# --- Menu management ----------------------------------------------------------------


@router.get("/menu-items", response_model=AdminMenuItemList)
def list_menu_items(_manager: CanView, db: DbSession) -> AdminMenuItemList:
    """Every item that isn't deleted, including disabled ones."""
    items = MenuManagementService(db).list_items()
    return AdminMenuItemList(
        items=[AdminMenuItemOut.from_model(item) for item in items],
        categories=category_options(),
    )


@router.post(
    "/menu-items",
    status_code=status.HTTP_201_CREATED,
    response_model=AdminMenuItemOut,
    responses={422: {"model": ErrorResponse, "description": "invalid_menu_item / price"}},
)
def add_menu_item(body: MenuItemCreate, _manager: CanAdd, db: DbSession) -> AdminMenuItemOut:
    """UC-12: add a menu item."""
    item = MenuManagementService(db).add_item(**body.model_dump())
    return AdminMenuItemOut.from_model(item)


@router.patch(
    "/menu-items/{item_id}",
    response_model=AdminMenuItemOut,
    responses={404: {"model": ErrorResponse, "description": "item_not_found"}},
)
def update_menu_item(
    item_id: int,
    body: MenuItemUpdate,
    _manager: CanUpdate,
    db: DbSession,
    images: ImageStorageDep,
) -> AdminMenuItemOut:
    """Open question 13: change any field, including price. Send only what changes.
    Replacing an uploaded image with a URL deletes the old uploaded file."""
    changes = body.model_dump(exclude_unset=True)
    item = MenuManagementService(db, images).update_item(item_id, changes)
    return AdminMenuItemOut.from_model(item)


@router.post("/menu-items/{item_id}/disable", response_model=AdminMenuItemOut)
def disable_menu_item(item_id: int, _manager: CanDisable, db: DbSession) -> AdminMenuItemOut:
    """UC-14 / client Q11: customers still see the item but can't add it (FR6)."""
    return AdminMenuItemOut.from_model(MenuManagementService(db).set_availability(item_id, False))


@router.post("/menu-items/{item_id}/enable", response_model=AdminMenuItemOut)
def enable_menu_item(item_id: int, _manager: CanDisable, db: DbSession) -> AdminMenuItemOut:
    return AdminMenuItemOut.from_model(MenuManagementService(db).set_availability(item_id, True))


@router.post("/menu-items/{item_id}/delete-request", response_model=DeleteRequestOut)
def request_delete(
    item_id: int, manager: CanDelete, auth: AuthServiceDep, db: DbSession
) -> DeleteRequestOut:
    """UC-13 step 1 (FR19): nothing is deleted; returns a short-lived confirmation token."""
    item = MenuManagementService(db).get_item(item_id)
    confirmation = auth.issue_delete_confirmation(manager, item.item_id)
    return DeleteRequestOut(
        item_id=item.item_id,
        name=item.name,
        confirmation_token=confirmation.token,
        expires_at=confirmation.expires_at,
    )


@router.delete(
    "/menu-items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        404: {"model": ErrorResponse, "description": "item_not_found"},
        409: {"model": ErrorResponse, "description": "confirmation_invalid"},
        428: {"model": ErrorResponse, "description": "confirmation_required"},
    },
)
def delete_menu_item(
    item_id: int,
    manager: CanDelete,
    auth: AuthServiceDep,
    db: DbSession,
    body: DeleteConfirm | None = None,
) -> None:
    """UC-13 step 2 (FR19): delete only with a valid confirmation token. Cancelling is
    simply never sending this request."""
    auth.verify_delete_confirmation(body.confirmation_token if body else None, manager, item_id)
    MenuManagementService(db).remove_item(item_id)
