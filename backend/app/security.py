import hashlib
import secrets
from datetime import timedelta

import bcrypt
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .models import ApiToken, utcnow

API_TOKEN_PREFIX = "twg_"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, hashed: str | None) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(password.encode()[:72], hashed.encode())
    except ValueError:
        return False


def issue_session_jwt(user_id: int) -> str:
    now = utcnow()
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(hours=settings.jwt_ttl_hours), "typ": "session"}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_session_jwt(token: str) -> int | None:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    if payload.get("typ") != "session":
        return None
    try:
        return int(payload["sub"])
    except (KeyError, ValueError):
        return None


def _sha256(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def create_api_token(session: Session, user_id: int, label: str = "") -> str:
    raw = API_TOKEN_PREFIX + secrets.token_urlsafe(32)
    session.add(ApiToken(user_id=user_id, token_hash=_sha256(raw), prefix=raw[:10], label=label[:80]))
    session.flush()
    return raw


def resolve_api_token(session: Session, raw: str) -> int | None:
    if not raw.startswith(API_TOKEN_PREFIX):
        return None
    token = session.scalars(select(ApiToken).where(ApiToken.token_hash == _sha256(raw))).first()
    if token is None or token.revoked_at is not None:
        return None
    now = utcnow()
    last = token.last_used_at
    if last is None or (now - (last if last.tzinfo else last.replace(tzinfo=now.tzinfo))).total_seconds() > 60:
        token.last_used_at = now
    return token.user_id


def resolve_bearer(session: Session, raw: str) -> int | None:
    """Accepts a Twiggy API token (MCP / automation) or a web session JWT."""
    raw = raw.strip()
    if raw.startswith(API_TOKEN_PREFIX):
        return resolve_api_token(session, raw)
    return decode_session_jwt(raw)
