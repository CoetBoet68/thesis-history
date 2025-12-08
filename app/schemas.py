from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Literal

from pydantic import BaseModel, Field


class ChatBase(BaseModel):
    name: str = Field(..., max_length=255)


class ChatCreate(BaseModel):
    name: Optional[str] = Field(default="New chat", max_length=255)


class ChatUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=255)


class ChatOut(ChatBase):
    id: int
    created_at: datetime
    updated_at: datetime
    last_activity_at: datetime

    class Config:
        orm_mode = True

RoleType = Literal["user", "assistant", "system"]


class MessageBase(BaseModel):
    role: RoleType
    content: str
    meta: Optional[Dict[str, Any]] = None


class MessageCreate(MessageBase):
    pass


class MessageOut(MessageBase):
    id: int
    chat_id: int
    created_at: datetime

    class Config:
        orm_mode = True


class ChatWithMessages(ChatOut):
    messages: List[MessageOut] = []
