"""Scriptable POS client for tests.

``FakePOSClient(outcomes=[...])`` plays one outcome per call (``"ok"``, ``"fail"``,
``"timeout"``, ``"reject"``, or ``"timeout_after_receive"`` - the POS stores the order
but the acknowledgement is lost), then ``default``. Like a real POS honouring the
idempotency key, it never stores the same order twice; ``created`` counts real POS
orders so tests can prove retries make no duplicates.
"""

from collections import deque
from collections.abc import Iterable
from datetime import UTC, datetime

from app.integrations.pos.base import (
    POSAck,
    POSOrderPayload,
    POSRejectedError,
    POSTimeoutError,
    POSUnavailableError,
)


class FakePOSClient:
    def __init__(self, outcomes: Iterable[str] = (), default: str = "ok") -> None:
        self.outcomes: deque[str] = deque(outcomes)
        self.default = default
        self.calls: list[POSOrderPayload] = []
        self.orders: dict[str, POSOrderPayload] = {}
        self.created = 0

    def script(self, *outcomes: str) -> None:
        self.outcomes.extend(outcomes)

    def _store(self, payload: POSOrderPayload) -> POSAck:
        if payload.idempotency_key not in self.orders:
            self.orders[payload.idempotency_key] = payload
            self.created += 1
        return POSAck(pos_reference=f"FAKE-{payload.order_id}", received_at=datetime.now(UTC))

    def send_order(self, payload: POSOrderPayload) -> POSAck:
        self.calls.append(payload)
        outcome = self.outcomes.popleft() if self.outcomes else self.default
        if outcome == "fail":
            raise POSUnavailableError("fake outage")
        if outcome == "timeout":
            raise POSTimeoutError("fake timeout")
        if outcome == "reject":
            raise POSRejectedError("fake rejection")
        if outcome == "timeout_after_receive":
            self._store(payload)
            raise POSTimeoutError("fake timeout after the POS stored the order")
        return self._store(payload)
