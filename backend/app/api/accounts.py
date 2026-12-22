from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select

from ..config import settings
from ..db import DB
from ..models import ApiToken, User, utcnow
from ..security import create_api_token, issue_session_jwt, verify_password
from ..services.users import build_profile, create_eval_user, create_user, profile_dict
from .deps import current_user

router = APIRouter(prefix="/api")

DietIn = Literal["veg", "jain", "eggetarian", "nonveg", "non-veg", "vegan"]


class ProfileIn(BaseModel):
    diet: DietIn = "nonveg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: int | None = 500
    address_line: str | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)


class SignupIn(ProfileIn):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(default="", max_length=120)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


def _session_payload(user: User) -> dict:
    return {"token": issue_session_jwt(user.id), "user": profile_dict(user)}


@router.post("/auth/signup", status_code=201)
def signup(*, body: SignupIn, db: DB):
    profile = build_profile(body.diet, body.allergens, body.city, body.budget, body.address_line, body.lat, body.lng)
    user = create_user(db, body.email, body.password, body.name, profile)
    return _session_payload(user)


@router.post("/auth/login")
def login(*, body: LoginIn, db: DB):
    user = db.scalars(select(User).where(User.email == body.email.lower())).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Wrong email or password")
    return _session_payload(user)


@router.get("/me")
def me(*, user: User = Depends(current_user)):
    return profile_dict(user)


@router.put("/me/profile")
def update_profile(*, body: ProfileIn, user: User = Depends(current_user), db: DB):
    profile = build_profile(body.diet, body.allergens, body.city, body.budget, body.address_line, body.lat, body.lng)
    db_user = db.get(User, user.id)
    for key, value in profile.items():
        setattr(db_user.profile, key, value)
    db.flush()
    return profile_dict(db_user)


class TokenIn(BaseModel):
    label: str = Field(default="MCP client", max_length=80)


@router.get("/me/tokens")
def list_tokens(*, user: User = Depends(current_user), db: DB):
    rows = db.scalars(
        select(ApiToken).where(ApiToken.user_id == user.id, ApiToken.revoked_at.is_(None)).order_by(ApiToken.id.desc())
    ).all()
    return [
        {"id": t.id, "label": t.label, "prefix": t.prefix, "created_at": t.created_at, "last_used_at": t.last_used_at}
        for t in rows
    ]


@router.post("/me/tokens", status_code=201)
def new_token(*, body: TokenIn, user: User = Depends(current_user), db: DB):
    return {"token": create_api_token(db, user.id, body.label), "label": body.label}


@router.delete("/me/tokens/{token_id}", status_code=204)
def revoke_token(*, token_id: int, user: User = Depends(current_user), db: DB):
    token = db.get(ApiToken, token_id)
    if token is None or token.user_id != user.id:
        raise HTTPException(status_code=404, detail="Token not found")
    token.revoked_at = utcnow()


class EvalProfileIn(BaseModel):
    diet: str = Field(default="nonveg", description="veg | jain | eggetarian | nonveg")
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: int | None = 500


@router.post("/eval/token")
def eval_token(*, body: EvalProfileIn, db: DB):
    """Creates a fresh user with this profile and returns an MCP bearer token for it."""
    if not settings.eval_token_enabled:
        raise HTTPException(status_code=404, detail="Not found")
    profile = build_profile(body.diet, body.allergens, body.city, body.budget)
    user = create_eval_user(db, profile)
    token = create_api_token(db, user.id, "eval")
    return {
        "token": token,
        "user_id": user.id,
        "profile": {k: v for k, v in profile_dict(user).items() if k != "email"},
    }
