"""Admin login. One admin account, set in .env. Tokens live in memory,
so restarting the server logs the admin out."""
import os
import secrets
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

load_dotenv()
ADMIN_USER = os.getenv("ADMIN_USER", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
PAGE = Path(__file__).resolve().parents[2] / "frontend" / "admin.html"

TOKEN_SECONDS = 2 * 60 * 60
MAX_FAILS, LOCK_SECONDS = 5, 300

_tokens = {}   # token -> (user, expiry time)
_fails = []    # times of recent wrong logins
_bearer = HTTPBearer(auto_error=False)
router = APIRouter()


class Login(BaseModel):
    username: str
    password: str


def _same(a, b):
    return secrets.compare_digest(a.encode(), b.encode())


def require_admin(cred: HTTPAuthorizationCredentials = Depends(_bearer)):
    """Add this to every admin route. Returns the user name for the audit log."""
    user, expiry = _tokens.get(cred.credentials if cred else "", (None, 0))
    if time.time() > expiry:
        raise HTTPException(401, "Please log in as admin.")
    return user


@router.get("/admin")
def admin_page():
    return FileResponse(PAGE)


@router.post("/admin/login")
def login(body: Login):
    if not ADMIN_USER or not ADMIN_PASSWORD:
        raise HTTPException(503, "Admin login is not set up in .env")
    now = time.time()
    _fails[:] = [t for t in _fails if now - t < LOCK_SECONDS]
    if len(_fails) >= MAX_FAILS:
        raise HTTPException(429, "Too many wrong tries. Wait 5 minutes.")
    ok_user = _same(body.username, ADMIN_USER)
    ok_pass = _same(body.password, ADMIN_PASSWORD)
    if not (ok_user and ok_pass):
        _fails.append(now)
        raise HTTPException(401, "Wrong username or password.")
    token = secrets.token_urlsafe(32)
    _tokens[token] = (ADMIN_USER, now + TOKEN_SECONDS)
    return {"token": token}


@router.get("/admin/me")
def me(user: str = Depends(require_admin)):
    return {"user": user}


@router.post("/admin/logout")
def logout(cred: HTTPAuthorizationCredentials = Depends(_bearer)):
    if cred:
        _tokens.pop(cred.credentials, None)
    return {"ok": True}