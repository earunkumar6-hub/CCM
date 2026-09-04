from datetime import datetime
from typing import Any, Generic, TypeVar, Optional

from pydantic import BaseModel

T = TypeVar("T")


class ErrorResponse(BaseModel):
    code: str
    message: str
    details: Optional[dict] = None
    timestamp: datetime = datetime.utcnow()


class SuccessResponse(BaseModel, Generic[T]):
    success: bool = True
    data: T
    timestamp: datetime = datetime.utcnow()


class PaginationParams(BaseModel):
    skip: int = 0
    limit: int = 50
    sort_by: Optional[str] = None
    sort_order: str = "asc"
