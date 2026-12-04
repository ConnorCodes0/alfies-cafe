"""Data access for manager accounts (NFR7). Accepts hashes only - never plaintext."""

from sqlalchemy import select

from app.data.repositories.base import Repository
from app.models import Manager, ManagerRole


class ManagerRepository(Repository):
    def get(self, manager_id: int) -> Manager | None:
        return self.db.get(Manager, manager_id)

    def get_by_username(self, username: str) -> Manager | None:
        return self.db.scalar(select(Manager).where(Manager.username == username))

    def add(
        self, username: str, credential_hash: str, role: ManagerRole = ManagerRole.MANAGER
    ) -> Manager:
        manager = Manager(
            username=username, credential_hash=credential_hash, role=ManagerRole(role).value
        )
        self.db.add(manager)
        self.db.flush()
        return manager
