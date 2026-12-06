"""Admin POS delivery and reconciliation routes (FR20, NFR7, NFR9, UC-15).

- ``GET  /api/admin/orders/undelivered``   paid orders the POS hasn't confirmed
- ``POST /api/admin/orders/{id}/pos-retry`` send one paid order to the POS again now
- ``GET  /api/admin/reconciliation``       unresolved payments + undelivered orders

Every route needs a manager session and the ``orders.view`` / ``orders.retry``
permission (NFR7). The admin UI is ``/admin/orders`` (Phase 8, ui-design.md §7.5).
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, POSDeliveryDep, require_json_write, require_permission
from app.core.config import get_settings
from app.data.repositories import OrderRepository, PaymentRepository
from app.models import AdminAction, Manager
from app.models.base import utc_now
from app.schemas.admin_orders import (
    ReconciliationOut,
    UndeliveredOrderList,
    UndeliveredOrderOut,
    UnresolvedPaymentOut,
)
from app.schemas.common import ErrorResponse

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

CanViewOrders = Annotated[Manager, Depends(require_permission(AdminAction.ORDERS_VIEW))]
CanRetryOrders = Annotated[Manager, Depends(require_permission(AdminAction.ORDERS_RETRY))]


def _undelivered(db: DbSession) -> list[UndeliveredOrderOut]:
    max_attempts = get_settings().pos_max_attempts
    return [
        UndeliveredOrderOut.from_model(order, max_attempts)
        for order in OrderRepository(db).list_undelivered()
    ]


@router.get("/orders/undelivered", response_model=UndeliveredOrderList)
def list_undelivered_orders(_manager: CanViewOrders, db: DbSession) -> UndeliveredOrderList:
    return UndeliveredOrderList(orders=_undelivered(db))


@router.post(
    "/orders/{order_id}/pos-retry",
    response_model=UndeliveredOrderOut,
    responses={
        404: {"model": ErrorResponse, "description": "order_not_found"},
        409: {"model": ErrorResponse, "description": "order_not_paid"},
    },
)
def retry_pos_delivery(
    order_id: int, _manager: CanRetryOrders, delivery: POSDeliveryDep
) -> UndeliveredOrderOut:
    order = delivery.retry_order(order_id)
    return UndeliveredOrderOut.from_model(order, get_settings().pos_max_attempts)


@router.get("/reconciliation", response_model=ReconciliationOut)
def reconciliation_report(_manager: CanViewOrders, db: DbSession) -> ReconciliationOut:
    payments = [
        UnresolvedPaymentOut(
            payment_id=p.payment_id,
            order_id=p.order_id,
            table_number=p.order.table_id,
            amount=p.amount,
            provider_reference=p.provider_reference,
            created_at=p.created_at,
        )
        for p in PaymentRepository(db).list_unresolved()
    ]
    return ReconciliationOut(
        generated_at=utc_now(), unresolved_payments=payments, undelivered_orders=_undelivered(db)
    )
