"""
Staff sign-in: two accounts (administration, reception), checked on the server.

Credentials come from environment variables or the local .env file (never from the source code).
Passwords are stored as PBKDF2-SHA256 hashes. A session is kept in server memory and holds only the
role and its expiry time; the browser receives a signed, HttpOnly cookie with a random session id.
Restarting the server signs everyone out.
"""
import hashlib
import hmac
import os
import secrets
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.config import BASE_DIR

ADMIN = "administration"
RECEPTION = "reception"
ROLES = (ADMIN, RECEPTION)   # also the only possible destinations after sign-in: /<role>

ENV_FILE = BASE_DIR / ".env"
PREFIXES = {ADMIN: "CINEBOOK_ADMIN", RECEPTION: "CINEBOOK_RECEPTION"}
COOKIE = "cinebook_staff"
SESSION_SECONDS = 8 * 60 * 60
ITERATIONS = 600_000


def hash_password(password: str, iterations: int = ITERATIONS) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt, expected = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations))
        return hmac.compare_digest(digest, bytes.fromhex(expected))
    except (ValueError, OverflowError):
        return False


def load_config(env_file=ENV_FILE):
    """Returns {"secret": ..., "accounts": {role: (username, hash)}}, or None if anything is missing."""
    values = {}
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            key, separator, value = line.strip().partition("=")
            if separator and not key.startswith("#"):
                values[key.strip()] = value.strip().strip("\"'")
    values.update({k: v for k, v in os.environ.items() if k.startswith("CINEBOOK_")})
    secret = values.get("CINEBOOK_SESSION_SECRET", "")
    accounts = {role: (values.get(f"{p}_USERNAME", ""), values.get(f"{p}_PASSWORD_HASH", ""))
                for role, p in PREFIXES.items()}
    if len(secret) < 32 or not all(name and hashed for name, hashed in accounts.values()):
        return None   # fail closed: nobody can sign in
    return {"secret": secret, "accounts": accounts}


def check_credentials(config, role: str, username: str, password: str) -> bool:
    """Only the account of the requested workspace is checked."""
    if config is None or role not in ROLES or len(password) > 200:
        return False
    expected_name, stored = config["accounts"][role]
    name_ok = hmac.compare_digest(username.strip().encode(), expected_name.encode())
    return verify_password(password, stored) and name_ok   # always hash, even for a wrong name


def _sign(secret: str, session_id: str) -> str:
    return hmac.new(secret.encode(), session_id.encode(), hashlib.sha256).hexdigest()


def _session_id(request: Request):
    config = request.app.state.auth
    session_id, _, signature = request.cookies.get(COOKIE, "").partition(".")
    if not config or not session_id or not hmac.compare_digest(
            signature.encode(), _sign(config["secret"], session_id).encode()):
        return None
    return session_id


def current_role(request: Request):
    session_id = _session_id(request)
    role, expires = request.app.state.sessions.get(session_id, (None, 0))
    return role if expires > time.time() else None


def end_session(request: Request, response) -> None:
    request.app.state.sessions.pop(_session_id(request), None)
    response.delete_cookie(COOKIE, path="/")


def start_session(request: Request, response, role: str) -> None:
    sessions, now = request.app.state.sessions, time.time()
    sessions.pop(_session_id(request), None)
    for old in [key for key, (_, expires) in list(sessions.items()) if expires <= now]:
        sessions.pop(old, None)
    session_id = secrets.token_urlsafe(32)
    sessions[session_id] = (role, now + SESSION_SECONDS)
    response.set_cookie(
        COOKIE, f"{session_id}.{_sign(request.app.state.auth['secret'], session_id)}",
        max_age=SESSION_SECONDS, path="/", httponly=True, samesite="lax",
        secure=request.url.scheme == "https",   # plain http://127.0.0.1 must keep working
    )


def required_role(method: str, path: str):
    """Which role a request needs; None means public."""
    path = path.rstrip("/")
    for role in ROLES:
        if path == f"/{role}" or path.startswith(f"/{role}/"):
            return role
    reading = method in ("GET", "HEAD", "OPTIONS")
    parts = path.split("/")[1:]
    if len(parts) < 2 or parts[0] != "api":
        return None
    resource = parts[1]
    if resource == "dashboard":                               # revenue and recent bookings
        return ADMIN
    if resource == "bookings":                                # customers' data; creating stays public
        return None if method == "POST" and len(parts) == 2 else ADMIN
    if resource in ("movies", "rooms", "showtimes"):          # reading stays public
        return None if reading else ADMIN
    return None


def is_allowed(request: Request, role: str) -> bool:
    return current_role(request) == role


def install_auth(app: FastAPI) -> None:
    app.state.auth = load_config()
    app.state.sessions = {}

    @app.middleware("http")
    async def protect_staff_routes(request: Request, call_next):
        path = request.scope["path"]          # the same path the router matches (not the Host header)
        role = required_role(request.method, path)
        if role is None:
            return await call_next(request)
        if not is_allowed(request, role):
            if path.startswith("/api/"):
                signed_in = current_role(request) is not None
                return JSONResponse({"detail": "Staff sign-in required."}, status_code=403 if signed_in else 401)
            return RedirectResponse(f"/staff/login?role={role}", status_code=303)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"   # no staff pages from the cache after logout
        return response
