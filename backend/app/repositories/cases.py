from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import NdrCase


class CaseRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_ndr_id(self, ndr_id: str) -> NdrCase | None:
        return self.session.scalar(select(NdrCase).where(NdrCase.ndr_id == ndr_id))

    def add(self, case: NdrCase) -> NdrCase:
        self.session.add(case)
        self.session.flush()
        return case
