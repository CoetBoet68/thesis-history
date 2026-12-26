from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from .. import models, schemas
from ..db import get_db
from ..security import get_current_user
from .chats import OwnedChat

router = APIRouter(
    prefix="/chats/{chat_id}/messages",
    tags=["messages"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=List[schemas.MessageOut])
def list_messages(chat: OwnedChat):
    return chat.messages


@router.post("", response_model=schemas.MessageOut, status_code=status.HTTP_201_CREATED)
def create_message(
    chat: OwnedChat,
    msg_in: schemas.MessageCreate,
    db: Session = Depends(get_db),
):
    msg = models.Message(
        chat_id=chat.id,
        role=msg_in.role,
        content=msg_in.content,
        meta=msg_in.meta,
    )
    db.add(msg)

    chat.last_activity_at = func.now()
    db.add(chat)

    db.commit()
    db.refresh(msg)
    return msg
