from __future__ import annotations

from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import get_db
from ..security import WorkspaceOwner, get_current_user

router = APIRouter(
    prefix="/chats",
    tags=["chats"],
    dependencies=[Depends(get_current_user)],
)


def get_owned_chat(
    chat_id: int,
    owner: WorkspaceOwner,
    db: Session = Depends(get_db),
) -> models.Chat:
    chat = db.query(models.Chat).filter_by(id=chat_id, owner_id=owner).one_or_none()
    if chat is None:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat


OwnedChat = Annotated[models.Chat, Depends(get_owned_chat)]


@router.post("", response_model=schemas.ChatOut, status_code=status.HTTP_201_CREATED)
def create_chat(
    chat_in: schemas.ChatCreate,
    owner: WorkspaceOwner,
    db: Session = Depends(get_db),
):
    chat = models.Chat(name=chat_in.name or "New chat", owner_id=owner)
    db.add(chat)
    db.commit()
    db.refresh(chat)
    return chat


@router.get("", response_model=List[schemas.ChatOut])
def list_chats(
    owner: WorkspaceOwner,
    db: Session = Depends(get_db),
):
    # order by last activity desc, then created_at desc
    chats = (
        db.query(models.Chat)
        .filter_by(owner_id=owner)
        .order_by(models.Chat.last_activity_at.desc(), models.Chat.created_at.desc())
        .all()
    )
    return chats


@router.get("/{chat_id}", response_model=schemas.ChatWithMessages)
def get_chat(chat: OwnedChat):
    return chat


@router.patch("/{chat_id}", response_model=schemas.ChatOut)
def update_chat(
    chat: OwnedChat,
    chat_update: schemas.ChatUpdate,
    db: Session = Depends(get_db),
):
    if chat_update.name is not None:
        chat.name = chat_update.name

    db.add(chat)
    db.commit()
    db.refresh(chat)
    return chat


@router.delete(
    "/{chat_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_chat(
    chat: OwnedChat,
    db: Session = Depends(get_db),
):
    db.delete(chat)
    db.commit()
    return None
