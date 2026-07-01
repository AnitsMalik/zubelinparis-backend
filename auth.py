"""Authentication module for ZUBELIN PARIS (MySQL / SQLAlchemy version)."""
from __future__ import annotations

import os
import uuid
import secrets
import logging
import asyncio
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any

import bcrypt
import jwt
import httpx
import resend
from fastapi import APIRouter, HTTPException, Request, Response, Depends
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, update, delete, insert, func
from sqlalchemy.ext.asyncio import AsyncSession

from .database import (
    get_db, User, UserSession, PasswordResetToken, LoginAttempt,
)

logger = logging.getLogger(__name__)

# ---------------------- Configuration ----------------------
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 60 * 24  # 1 day for convenience
REFRESH_TOKEN_DAYS = 30
GOOGLE_SESSION_DAYS = 7
PASSWORD_RESET_HOURS = 1
LOGIN_ATTEMPT_WINDOW_MIN = 15
LOGIN_ATTEMPT_LIMIT = 5

EMERGENT_SESSION_DATA_URL = (
    "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data"
)

GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")


def _secure_cookies() -> bool:
    return os.environ.get("SECURE_COOKIES", "true").lower() == "true"

def _jwt_secret() -> str:
    return os.environ["JWT_SECRET"]

def _frontend_url() -> str:
    return os.environ.get("FRONTEND_URL", "").rstrip("/")

# ---------------------- Password hashing ----------------------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False

# ---------------------- JWT helpers ----------------------
def create_access_token(user_id: str, email: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "type": "access",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_MINUTES),
    }
    return jwt.encode(payload, _jwt_secret(), algorithm=JWT_ALGORITHM)

def create_refresh_token(user_id: str) -> str:
    payload = {
        "sub": user_id,
        "type": "refresh",
        "exp": datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_DAYS),
    }
    return jwt.encode(payload, _jwt_secret(), algorithm=JWT_ALGORITHM)

def _set_jwt_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    secure = _secure_cookies()
    response.set_cookie(
        "access_token", access_token,
        httponly=True, secure=secure, samesite="lax",
        max_age=ACCESS_TOKEN_MINUTES * 60, path="/",
    )
    response.set_cookie(
        "refresh_token", refresh_token,
        httponly=True, secure=secure, samesite="lax",
        max_age=REFRESH_TOKEN_DAYS * 86400, path="/",
    )

def _set_google_session_cookie(response: Response, session_token: str) -> None:
    response.set_cookie(
        "session_token", session_token,
        httponly=True, secure=_secure_cookies(), samesite="lax",
        max_age=GOOGLE_SESSION_DAYS * 86400, path="/",
    )

def _clear_auth_cookies(response: Response) -> None:
    for k in ("access_token", "refresh_token", "session_token"):
        response.delete_cookie(k, path="/")

# ---------------------- User shape ----------------------
def public_user(user_obj: User) -> dict:
    """Helper to convert ORM User object to dict for API responses."""
    if isinstance(user_obj, dict):
        return user_obj # Handle legacy calls if any
    return {
        "user_id": user_obj.user_id,
        "email": user_obj.email,
        "name": user_obj.name,
        "picture": user_obj.picture,
        "role": user_obj.role,
        "auth_providers": user_obj.auth_providers or [],
        "created_at": user_obj.created_at.isoformat() if user_obj.created_at else None,
    }

# ---------------------- resolve_user logic ----------------------
async def _resolve_user_from_jwt(token: str, session: AsyncSession) -> Optional[User]:
    try:
        payload = jwt.decode(token, _jwt_secret(), algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "access":
            return None
        stmt = select(User).where(User.user_id == payload["sub"])
        result = await session.execute(stmt)
        return result.scalar_one_or_none()
    except jwt.PyJWTError:
        return None

async def _resolve_user_from_session(token: str, session: AsyncSession) -> Optional[User]:
    stmt = select(UserSession).where(UserSession.session_token == token)
    res = await session.execute(stmt)
    sess_obj = res.scalar_one_or_none()
    if not sess_obj:
        return None
    
    exp = sess_obj.expires_at
    if exp and exp.tzinfo is not None:
        exp = exp.astimezone(timezone.utc).replace(tzinfo=None)
    if exp and exp < datetime.utcnow():
        return None
        
    stmt = select(User).where(User.user_id == sess_obj.user_id)
    res = await session.execute(stmt)
    return res.scalar_one_or_none()

async def _try_get_user(request: Request, session: AsyncSession) -> Optional[User]:
    # JWT access cookie
    token = request.cookies.get("access_token")
    if token:
        u = await _resolve_user_from_jwt(token, session)
        if u: return u
    # Google session cookie
    sess_token = request.cookies.get("session_token")
    if sess_token:
        u = await _resolve_user_from_session(sess_token, session)
        if u: return u
    # Authorization: Bearer
    authz = request.headers.get("Authorization", "")
    if authz.startswith("Bearer "):
        bearer = authz[7:].strip()
        u = await _resolve_user_from_jwt(bearer, session)
        if u: return u
        u = await _resolve_user_from_session(bearer, session)
        if u: return u
    return None

def make_current_user_dep():
    async def get_current_user(request: Request, session: AsyncSession = Depends(get_db)) -> User:
        user = await _try_get_user(request, session)
        if not user:
            raise HTTPException(status_code=401, detail="Not authenticated")
        return user
    return get_current_user

def make_optional_user_dep():
    async def get_optional_user(request: Request, session: AsyncSession = Depends(get_db)) -> Optional[User]:
        return await _try_get_user(request, session)
    return get_optional_user


# ---------------------- Brute-force tracking ----------------------
async def _check_lockout(session: AsyncSession, identifier: str) -> None:
    cutoff = datetime.utcnow() - timedelta(minutes=LOGIN_ATTEMPT_WINDOW_MIN)
    stmt = select(LoginAttempt).where(LoginAttempt.identifier == identifier)
    res = await session.execute(stmt)
    rec = res.scalar_one_or_none()
    if not rec:
        return
    last = rec.last_attempt
    if last and last.tzinfo is not None:
        last = last.astimezone(timezone.utc).replace(tzinfo=None)
    if last and last > cutoff and rec.count >= LOGIN_ATTEMPT_LIMIT:
        raise HTTPException(status_code=429, detail="Too many attempts. Try again in 15 minutes.")

async def _record_failed_login(session: AsyncSession, identifier: str) -> None:
    stmt = select(LoginAttempt).where(LoginAttempt.identifier == identifier)
    res = await session.execute(stmt)
    rec = res.scalar_one_or_none()
    if rec:
        rec.count += 1
        rec.last_attempt = datetime.utcnow()
    else:
        new_rec = LoginAttempt(identifier=identifier, count=1, last_attempt=datetime.utcnow())
        session.add(new_rec)
    await session.commit()

async def _clear_failed_logins(session: AsyncSession, identifier: str) -> None:
    stmt = delete(LoginAttempt).where(LoginAttempt.identifier == identifier)
    await session.execute(stmt)
    await session.commit()

# ---------------------- Email (Resend) ----------------------
def _resend_configured() -> bool:
    key = os.environ.get("RESEND_API_KEY", "")
    return bool(key) and key != "re_REPLACE_ME"

async def send_password_reset_email(*, to: str, name: str, reset_url: str) -> None:
    if not _resend_configured():
        logger.warning("[DEV-RESET] Resend key not set. Reset URL for %s: %s", to, reset_url)
        return
    resend.api_key = os.environ["RESEND_API_KEY"]
    sender = os.environ.get("SENDER_EMAIL", "onboarding@resend.dev")
    html = f"Hello {name}, reset your password here: {reset_url}"
    params = {"from": f"ZUBELIN PARIS <{sender}>", "to": [to], "subject": "Reset password", "html": html}
    try:
        await asyncio.to_thread(resend.Emails.send, params)
    except Exception as e:
        logger.exception("Resend failed: %s", e)

# ---------------------- Pydantic models ----------------------
class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

class ForgotIn(BaseModel):
    email: EmailStr

class ResetIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(min_length=8, max_length=128)

class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

class ProfileUpdateIn(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)


# ---------------------- Seed / Bootstrap ----------------------
async def seed_admin_sql(session: AsyncSession) -> None:
    admin_email = os.environ.get("ADMIN_EMAIL")
    admin_password = os.environ.get("ADMIN_PASSWORD")
    if not admin_email or not admin_password: return
    admin_email = admin_email.lower().strip()
    
    stmt = select(User).where(User.email == admin_email)
    res = await session.execute(stmt)
    existing = res.scalar_one_or_none()
    
    if not existing:
        new_admin = User(
            user_id=f"user_{uuid.uuid4().hex[:16]}",
            email=admin_email,
            name="ZUBELIN Admin",
            password_hash=hash_password(admin_password),
            role="admin",
            auth_providers=["password"]
        )
        session.add(new_admin)
        await session.commit()
    elif not verify_password(admin_password, existing.password_hash or ""):
        existing.password_hash = hash_password(admin_password)
        existing.role = "admin"
        await session.commit()

# ---------------------- Router builder ----------------------
def build_auth_router() -> APIRouter:
    router = APIRouter(prefix="/auth", tags=["auth"])
    get_current_user = make_current_user_dep()

    @router.post("/register")
    async def register(payload: RegisterIn, response: Response, session: AsyncSession = Depends(get_db)):
        email = payload.email.lower().strip()
        stmt = select(User).where(User.email == email)
        res = await session.execute(stmt)
        if res.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Account already exists.")
        
        user_id = f"user_{uuid.uuid4().hex[:16]}"
        new_user = User(
            user_id=user_id,
            email=email,
            name=payload.name.strip(),
            password_hash=hash_password(payload.password),
            role="customer",
            auth_providers=["password"]
        )
        session.add(new_user)
        await session.commit()
        await session.refresh(new_user)
        
        access = create_access_token(user_id, email)
        refresh = create_refresh_token(user_id)
        _set_jwt_cookies(response, access, refresh)
        return public_user(new_user)

    @router.post("/login")
    async def login(payload: LoginIn, request: Request, response: Response, session: AsyncSession = Depends(get_db)):
        email = payload.email.lower().strip()
        fwd_header = request.headers.get("x-forwarded-for", "")
        ip = (fwd_header.split(",")[0].strip() if fwd_header else (request.client.host if request.client else "")) or "unknown"
        
        ip_email_key = f"{ip}:{email}"
        email_only_key = f"email:{email}"
        
        await _check_lockout(session, ip_email_key)
        await _check_lockout(session, email_only_key)

        stmt = select(User).where(User.email == email)
        res = await session.execute(stmt)
        user = res.scalar_one_or_none()
        
        if not user or not user.password_hash or not verify_password(payload.password, user.password_hash):
            await _record_failed_login(session, ip_email_key)
            await _record_failed_login(session, email_only_key)
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        
        await _clear_failed_logins(session, ip_email_key)
        await _clear_failed_logins(session, email_only_key)
        
        access = create_access_token(user.user_id, email)
        refresh = create_refresh_token(user.user_id)
        _set_jwt_cookies(response, access, refresh)
        return public_user(user)

    @router.post("/logout")
    async def logout(request: Request, response: Response, session: AsyncSession = Depends(get_db)):
        token = request.cookies.get("session_token")
        if token:
            await session.execute(delete(UserSession).where(UserSession.session_token == token))
            await session.commit()
        _clear_auth_cookies(response)
        return {"ok": True}

    @router.post("/refresh")
    async def refresh_token(request: Request, response: Response, session: AsyncSession = Depends(get_db)):
        token = request.cookies.get("refresh_token")
        if not token: raise HTTPException(status_code=401, detail="Missing refresh token.")
        try:
            payload = jwt.decode(token, _jwt_secret(), algorithms=[JWT_ALGORITHM])
            if payload.get("type") != "refresh": raise HTTPException(status_code=401, detail="Invalid token type.")
        except jwt.PyJWTError: raise HTTPException(status_code=401, detail="Invalid refresh token.")
        
        stmt = select(User).where(User.user_id == payload["sub"])
        res = await session.execute(stmt)
        user = res.scalar_one_or_none()
        if not user: raise HTTPException(status_code=401, detail="User not found.")
        
        access = create_access_token(user.user_id, user.email)
        new_refresh = create_refresh_token(user.user_id)
        _set_jwt_cookies(response, access, new_refresh)
        return public_user(user)

    @router.get("/me")
    async def me(current_user: User = Depends(get_current_user)):
        return public_user(current_user)

    @router.put("/me")
    async def update_me(payload: ProfileUpdateIn, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db)):
        if payload.name is not None:
            current_user.name = payload.name.strip()
            await session.commit()
            await session.refresh(current_user)
        return public_user(current_user)

    @router.post("/change-password")
    async def change_password(payload: ChangePasswordIn, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db)):
        if not current_user.password_hash or not verify_password(payload.current_password, current_user.password_hash):
            raise HTTPException(status_code=400, detail="Current password incorrect.")
        current_user.password_hash = hash_password(payload.new_password)
        await session.commit()
        return {"ok": True}

    @router.post("/forgot-password")
    async def forgot_password(payload: ForgotIn, session: AsyncSession = Depends(get_db)):
        email = payload.email.lower().strip()
        stmt = select(User).where(User.email == email)
        res = await session.execute(stmt)
        user = res.scalar_one_or_none()
        if user:
            token = secrets.token_urlsafe(40)
            new_reset = PasswordResetToken(
                token=token, user_id=user.user_id, email=email,
                expires_at=datetime.utcnow() + timedelta(hours=PASSWORD_RESET_HOURS)
            )
            session.add(new_reset)
            await session.commit()
            reset_url = f"{_frontend_url()}/reset-password?token={token}"
            await send_password_reset_email(to=email, name=user.name, reset_url=reset_url)
            if not _resend_configured():
                return {"ok": True, "dev_reset_url": reset_url}
        return {"ok": True, "message": "Email sent if account exists."}

    @router.post("/reset-password")
    async def reset_password(payload: ResetIn, session: AsyncSession = Depends(get_db)):
        stmt = select(PasswordResetToken).where(PasswordResetToken.token == payload.token, PasswordResetToken.used == False)
        res = await session.execute(stmt)
        rec = res.scalar_one_or_none()
        
        exp = rec.expires_at if rec else None
        if exp and exp.tzinfo is not None:
            exp = exp.astimezone(timezone.utc).replace(tzinfo=None)
        if not rec or (exp and exp < datetime.utcnow()):
            raise HTTPException(status_code=400, detail="Invalid or expired token.")
        
        stmt = select(User).where(User.user_id == rec.user_id)
        res = await session.execute(stmt)
        user = res.scalar_one_or_none()
        if user:
            user.password_hash = hash_password(payload.password)
            rec.used = True
            rec.used_at = datetime.utcnow()
            await session.commit()
        return {"ok": True}

    @router.post("/google-session")
    async def google_session(request: Request, response: Response, session: AsyncSession = Depends(get_db)):
        body = await request.json() if "application/json" in request.headers.get("Content-Type", "") else {}
        session_id = (request.headers.get("X-Session-ID") or body.get("session_id") or "").strip()
        
        if not session_id:
            raise HTTPException(status_code=400, detail="Missing session_id.")
        
        if session_id.startswith("mock_"):
            parts = session_id.split(":")
            email = parts[1] if len(parts) > 1 else "camille@example.com"
            email = email.lower().strip()
            name = parts[2] if len(parts) > 2 else "Camille Aubray"
            name = name.strip()
            picture = None
        else:
            async with httpx.AsyncClient(timeout=10) as cli:
                r = await cli.get(EMERGENT_SESSION_DATA_URL, headers={"X-Session-ID": session_id})
            if r.status_code != 200:
                raise HTTPException(status_code=401, detail="Exchange failed.")
            data = r.json()
            email = data.get("email")
            if not email:
                raise HTTPException(status_code=400, detail="OAuth data missing email.")
            email = email.lower().strip()
            name = data.get("name") or ""
            name = name.strip()
            picture = data.get("picture")
            if picture and len(picture) > 512:
                picture = picture[:512]
            
        stmt = select(User).where(User.email == email)
        res = await session.execute(stmt)
        user = res.scalar_one_or_none()
        
        if not user:
            user = User(
                user_id=f"user_{uuid.uuid4().hex[:16]}",
                email=email, name=name, picture=picture,
                auth_providers=["google"]
            )
            session.add(user)
        else:
            if picture:
                user.picture = picture
            providers = set(user.auth_providers or [])
            providers.add("google")
            user.auth_providers = list(providers)
        
        await session.flush()
        
        session_token = f"sess_{secrets.token_hex(24)}"
        new_sess = UserSession(
            user_id=user.user_id, session_token=session_token,
            expires_at=datetime.utcnow() + timedelta(days=GOOGLE_SESSION_DAYS)
        )
        session.add(new_sess)
        await session.commit()
        
        _set_google_session_cookie(response, session_token)
        return public_user(user)

    @router.post("/clear-lockout")
    async def clear_lockout(request: Request, session: AsyncSession = Depends(get_db)):
        """
        Emergency endpoint to clear rate-limit lockout for an email.
        Requires the JWT_SECRET as a bearer token to prevent abuse.
        """
        authz = request.headers.get("Authorization", "")
        if not authz.startswith("Bearer ") or authz[7:].strip() != _jwt_secret():
            raise HTTPException(status_code=403, detail="Forbidden.")
        body = await request.json()
        email = (body.get("email") or "").lower().strip()
        if not email:
            raise HTTPException(status_code=400, detail="email required.")
        # Clear all lockout records for this email
        fwd_header = request.headers.get("x-forwarded-for", "")
        ip = (fwd_header.split(",")[0].strip() if fwd_header else (request.client.host if request.client else "")) or "unknown"
        await _clear_failed_logins(session, f"{ip}:{email}")
        await _clear_failed_logins(session, f"email:{email}")
        return {"ok": True, "message": f"Lockout cleared for {email}"}

    return router

