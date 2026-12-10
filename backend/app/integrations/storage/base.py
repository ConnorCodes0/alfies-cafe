"""Image storage interface (FR18, UC-12/13), so cloud storage can replace local disk later.

Like the payment and POS adapters, ``MenuImageService`` only talks to this protocol.
Callers pass already-validated, re-encoded bytes and a fixed extension; the storage
chooses the name (``uuid4``), so no user input ever reaches a file path.
"""

from typing import Protocol

# The only extensions a stored image may have (chosen from Pillow's detected format).
ALLOWED_EXTENSIONS = frozenset({"jpg", "png", "webp"})


class ImageStorage(Protocol):
    def save(self, data: bytes, extension: str) -> str:
        """Store the bytes under a new random name and return the public URL path
        (for example ``/media/menu/<uuid>.jpg``)."""
        ...

    def delete(self, url: str) -> bool:
        """Remove a stored image by its URL. Returns False (and does nothing) for a URL
        this storage didn't create, such as an external ``https://`` link."""
        ...

    def owns(self, url: str) -> bool:
        """True only for a well-formed URL of an image this storage created."""
        ...
