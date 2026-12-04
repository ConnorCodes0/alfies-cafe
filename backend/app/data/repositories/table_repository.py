"""Data access for cafe_table and customer_session (FR1, FR2)."""

import secrets

from sqlalchemy import select

from app.data.repositories.base import Repository
from app.models import Basket, CafeTable, CustomerSession


class TableRepository(Repository):
    def get(self, table_id: int) -> CafeTable | None:
        return self.db.get(CafeTable, table_id)

    def get_by_qr_reference(self, qr_reference: str) -> CafeTable | None:
        return self.db.scalar(select(CafeTable).where(CafeTable.qr_reference == qr_reference))

    def list_all(self) -> list[CafeTable]:
        return list(self.db.scalars(select(CafeTable).order_by(CafeTable.table_id)))

    def add(self, qr_reference: str) -> CafeTable:
        table = CafeTable(qr_reference=qr_reference)
        self.db.add(table)
        self.db.flush()
        return table


class SessionRepository(Repository):
    def get(self, session_id: str) -> CustomerSession | None:
        return self.db.get(CustomerSession, session_id)

    def create(self, table: CafeTable) -> CustomerSession:
        """Create a session for a table, with its (empty) basket - ERD 1:1."""
        session = CustomerSession(session_id=secrets.token_urlsafe(32), table=table)
        session.basket = Basket()
        self.db.add(session)
        self.db.flush()
        return session
