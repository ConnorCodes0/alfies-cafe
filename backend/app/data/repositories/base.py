"""Shared repository plumbing.

Repositories only read and write rows. They ``flush`` so generated IDs are available,
but never ``commit``: the service layer owns the transaction (unit of work), and the
business rules (FR6, FR13, FR14, FR19, FR20) live in the services, not here.
"""

from sqlalchemy.orm import Session


class Repository:
    def __init__(self, db: Session) -> None:
        self.db = db
