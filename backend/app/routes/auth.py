"""Register, log in, demo login, and "who am I"."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app import database as db
from app.config import settings
from app.security import create_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Login"])


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=6, max_length=128)
    language: str = "en"


class LoginIn(BaseModel):
    email: str
    password: str


def _session(user: dict) -> dict:
    return {"token": create_token(user["id"]), "user": db.public_user(user)}


def ensure_demo_user() -> dict:
    user = db.get_user_by_email(settings.DEMO_EMAIL)
    if not user:
        user = db.create_user("Demo User", settings.DEMO_EMAIL, hash_password(settings.DEMO_PASSWORD))
    return user


@router.post("/register")
def register(body: RegisterIn):
    email = body.email.lower().strip()
    if "@" not in email:
        raise HTTPException(400, "Please enter a valid email address.")
    if db.get_user_by_email(email):
        raise HTTPException(400, "An account with this email already exists. Try logging in.")
    user = db.create_user(body.name.strip(), email, hash_password(body.password),
                          body.language if body.language in ("en", "hi", "mr") else "en")
    return _session(user)


@router.post("/login")
def login(body: LoginIn):
    user = db.get_user_by_email(body.email)
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(400, "Wrong email or password.")
    return _session(user)


@router.post("/demo")
def demo_login():
    """One-click login with the shared demo account (handy for presentations)."""
    return _session(ensure_demo_user())


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return db.public_user(user)
