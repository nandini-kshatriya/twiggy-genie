from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import selectinload

from ..db import session_scope
from ..models import User
from ..security import resolve_bearer
from ..services.context import UserContext, load_user_context


def current_user(authorization: str | None = Header(default=None)) -> User:
    """Resolves the caller in a short session of its own, so long-lived requests (SSE, chat) hold no connection."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    with session_scope() as s:
        user_id = resolve_bearer(s, authorization[7:])
        user = s.get(User, user_id, options=[selectinload(User.profile)]) if user_id else None
        if user is None:
            raise HTTPException(status_code=401, detail="Invalid or expired token")
        return user


def current_ctx(user: User = Depends(current_user)) -> UserContext:
    with session_scope() as s:
        return load_user_context(s, user.id)
