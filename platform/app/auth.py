"""Accounts: PBKDF2-SHA256 password hashes, random session tokens in HttpOnly cookies.
The database keeps only a SHA-256 of each session token, so a leaked database cannot log anyone in."""
import hashlib
import hmac
import secrets

from fastapi import HTTPException, Request

from . import db

SESSION_COOKIE = "nn_session"
SESSION_DAYS = 30
PBKDF2_ROUNDS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ROUNDS)
    return f"pbkdf2${PBKDF2_ROUNDS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, rounds, salt, digest = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(dk.hex(), digest)
    except ValueError:
        return False


def _token_id(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(user_id: int, user_agent: str = "") -> str:
    token = secrets.token_urlsafe(32)
    with db.tx() as con:
        con.execute("DELETE FROM sessions WHERE expires < ?", (db.now(),))
        con.execute("INSERT INTO sessions(token, user_id, expires, created_at, user_agent) VALUES (?,?,?,?,?)",
                    (_token_id(token), user_id, db.now() + SESSION_DAYS * 86400, db.now(), user_agent[:200]))
    return token


def drop_session(token: str):
    with db.tx() as con:
        con.execute("DELETE FROM sessions WHERE token = ?", (_token_id(token),))


def current_user(request: Request) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(401, "Please log in")
    user = db.one("""SELECT u.id, u.name, u.email, u.phone, u.lang FROM sessions s JOIN users u ON u.id = s.user_id
                     WHERE s.token = ? AND s.expires > ?""", (_token_id(token), db.now()))
    if not user:
        raise HTTPException(401, "Session expired, please log in again")
    return user


ROLE_RANK = {"viewer": 1, "guardian": 2, "owner": 3}


def require_role(user: dict, elder_id: int, minimum: str = "viewer") -> str:
    """Every elder endpoint goes through this: no membership, no data."""
    m = db.one("SELECT role FROM memberships WHERE user_id = ? AND elder_id = ?", (user["id"], elder_id))
    if not m:
        raise HTTPException(404, "Not found")
    if ROLE_RANK[m["role"]] < ROLE_RANK[minimum]:
        raise HTTPException(403, f"Needs {minimum} access")
    return m["role"]
