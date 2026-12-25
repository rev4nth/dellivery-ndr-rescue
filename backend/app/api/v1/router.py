from fastapi import APIRouter, Depends

from app.api.deps import require_operator
from app.api.v1 import desk, status

api_router = APIRouter()
api_router.include_router(status.router, tags=["status"])
api_router.include_router(desk.router, tags=["desk"], dependencies=[Depends(require_operator)])
