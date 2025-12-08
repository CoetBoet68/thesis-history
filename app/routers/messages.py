from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from .. import models, schemas
from ..db import get_db
from ..security import get_current_user

router = APIRouter(
    prefix="/chats/{chat_id}/messages",
    tags=["messages"],
    dependencies=[Depends(get_current_user)],
)


def _get_chat_or_404(chat_id: int, db: Session) -> models.Chat:
    chat = db.query(models.Chat).filter(models.Chat.id == chat_id).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat


@router.get("", response_model=List[schemas.MessageOut])
def list_messages(
    chat_id: int,
    db: Session = Depends(get_db),
):
    _get_chat_or_404(chat_id, db)

    messages = (
        db.query(models.Message)
        .filter(models.Message.chat_id == chat_id)
        .order_by(models.Message.created_at.asc())
        .all()
    )
    return messages


@router.post("", response_model=schemas.MessageOut, status_code=status.HTTP_201_CREATED)
def create_message(
    chat_id: int,
    msg_in: schemas.MessageCreate,
    db: Session = Depends(get_db),
):
    chat = _get_chat_or_404(chat_id, db)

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
