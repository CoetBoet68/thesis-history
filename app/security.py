from __future__ import annotations

from secrets import compare_digest
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Response, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from .config import settings
from .models import LEGACY_OWNER

security = HTTPBasic()


def get_current_user(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    correct_username = settings.basic_auth_user
    correct_password = settings.basic_auth_password

    username_ok = compare_digest(credentials.username.encode(), correct_username.encode())
    password_ok = compare_digest(credentials.password.encode(), correct_password.encode())
    if not (username_ok and password_ok):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


def get_workspace_owner(
    response: Response,
    _service: str = Depends(get_current_user),
    owners: list[str] | None = Header(None, alias="X-Workspace-Owner"),
) -> UUID:
    """Only the authenticated bridge can assert the signed-in account."""
    response.headers["Cache-Control"] = "no-store"
    if owners is None:
        return LEGACY_OWNER
    if len(owners) == 1:
        try:
            owner = UUID(owners[0])
        except ValueError:
            pass
        else:
            if owner.int and str(owner) == owners[0].lower():
                # FastAPI merges this into successful route responses, including
                # 204 deletes. An HTTPException builds its own error response.
                response.headers["X-Workspace-Owner"] = owners[0]
                return owner
    raise HTTPException(status_code=400, detail="Invalid workspace owner")


WorkspaceOwner = Annotated[UUID, Depends(get_workspace_owner)]
