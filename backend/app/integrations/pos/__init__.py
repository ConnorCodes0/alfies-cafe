"""POS adapters (FR20). Only the stub exists until the café's POS API is known."""

from app.integrations.pos.base import (
    DeferredPOSService,
    POSAck,
    POSClient,
    POSError,
    POSOrderLine,
    POSOrderPayload,
    POSRejectedError,
    POSService,
    POSTimeoutError,
    POSUnavailableError,
)
from app.integrations.pos.fake import FakePOSClient
from app.integrations.pos.stub import StubMode, StubPOSClient

__all__ = [
    "DeferredPOSService",
    "FakePOSClient",
    "POSAck",
    "POSClient",
    "POSError",
    "POSOrderLine",
    "POSOrderPayload",
    "POSRejectedError",
    "POSService",
    "POSTimeoutError",
    "POSUnavailableError",
    "StubMode",
    "StubPOSClient",
]
