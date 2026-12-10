"""In-memory stand-in for the café POS (Phase 5, Open question 5: vendor unknown).

``StubPOSClient`` keeps the orders it has received in memory, keyed by the idempotency
key, so sending the same order twice returns the first acknowledgement instead of a
second POS order. ``mode`` makes it succeed, fail (outage), time out or reject, so the
failure paths in diagrams/08 can be tried locally (``POS_STUB_MODE``).
"""

import logging
import threading
from datetime import UTC, datetime
from enum import StrEnum

from app.integrations.pos.base import (
    POSAck,
    POSOrderPayload,
    POSRejectedError,
    POSTimeoutError,
    POSUnavailableError,
)

logger = logging.getLogger(__name__)


class StubMode(StrEnum):
    SUCCEED = "succeed"
    FAIL = "fail"
    TIMEOUT = "timeout"
    REJECT = "reject"


class StubPOSClient:
    def __init__(self, mode: StubMode | str = StubMode.SUCCEED) -> None:
        self.mode = StubMode(mode)
        self.orders: dict[str, POSOrderPayload] = {}
        self.acks: dict[str, POSAck] = {}
        self.calls = 0
        self._lock = threading.Lock()

    def send_order(self, payload: POSOrderPayload) -> POSAck:
        with self._lock:
            self.calls += 1
            mode = self.mode
            if mode == StubMode.FAIL:
                raise POSUnavailableError("stub POS unavailable")
            if mode == StubMode.TIMEOUT:
                raise POSTimeoutError("stub POS did not acknowledge in time")
            if mode == StubMode.REJECT:
                raise POSRejectedError("stub POS rejected the order")
            key = payload.idempotency_key
            existing = self.acks.get(key)
            if existing is not None:
                return existing  # idempotent: no second POS order
            ack = POSAck(pos_reference=f"STUB-{payload.order_id}", received_at=datetime.now(UTC))
            self.orders[key] = payload
            self.acks[key] = ack
            logger.info(
                "stub POS received order %s (table %s)", payload.order_id, payload.table_number
            )
            return ack
