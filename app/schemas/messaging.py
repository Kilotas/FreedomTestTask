from enum import Enum
from typing import Any

from pydantic import BaseModel


class NoteOperation(str, Enum):
    CREATE = "create"
    GET = "get"
    GET_MANY = "get_many"
    UPDATE = "update"
    ARCHIVE = "archive"
    DELETE = "delete"


class MessageRequest(BaseModel):
    operation: NoteOperation
    payload: dict[str, Any]


class MessageResponse(BaseModel):
    success: bool
    data: Any = None
    error: str | None = None
