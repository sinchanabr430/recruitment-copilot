"""Account creation and sign-in (PBKDF2-SHA256 password hashing, standard library only)."""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from src.storage import db

ROLES = ("candidate", "recruiter")          # roles anyone may sign up for
ADMIN_ROLE = "admin"                         # created only by an administrator / the setup script
PBKDF2_ITERATIONS = 200_000
MIN_PASSWORD_LENGTH = 8
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


class AuthError(Exception):
    """Raised with a message that is safe to show to the user."""


@dataclass
class User:
    id: int
    name: str
    email: str
    role: str

    def to_session(self) -> dict:
        return {"id": self.id, "name": self.name, "email": self.email, "role": self.role}


def _hash_password(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS).hex()


def register_user(name: str, email: str, password: str, role: str,
                  db_path: Optional[Path] = None) -> User:
    """Public sign-up (candidate or recruiter only)."""
    if role not in ROLES:
        raise AuthError("Please choose an account type.")
    return _create_account(name, email, password, role, db_path)


def create_admin_user(name: str, email: str, password: str, db_path: Optional[Path] = None) -> User:
    """Create an administrator. Not reachable from the public sign-up form."""
    return _create_account(name, email, password, ADMIN_ROLE, db_path)


def _create_account(name: str, email: str, password: str, role: str, db_path: Optional[Path]) -> User:
    name, email = (name or "").strip(), (email or "").strip().lower()
    if not name or len(name) > 100:
        raise AuthError("Please enter your name.")
    if not _EMAIL_RE.match(email):
        raise AuthError("Please enter a valid email address.")
    if len(password or "") < MIN_PASSWORD_LENGTH:
        raise AuthError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    salt = os.urandom(16)
    try:
        uid = db.create_user(name, email, _hash_password(password, salt), salt.hex(), role, db_path)
    except sqlite3.IntegrityError:
        raise AuthError("An account with this email already exists. Please sign in.") from None
    return User(uid, name, email, role)


def authenticate(email: str, password: str, db_path: Optional[Path] = None,
                 expected_role: Optional[str] = None) -> User:
    """Check credentials. With expected_role, the account must belong to that portal."""
    row = db.get_user_by_email((email or "").strip().lower(), db_path)
    # same error for unknown e-mail and wrong password (does not reveal which accounts exist)
    if not row:
        raise AuthError("Invalid email or password.")
    expected = _hash_password(password or "", bytes.fromhex(row["salt"]))
    if not hmac.compare_digest(expected, row["password_hash"]):
        raise AuthError("Invalid email or password.")
    if not row.get("active", 1):
        raise AuthError("This account has been disabled. Please contact an administrator.")
    if expected_role and row["role"] != expected_role:
        raise AuthError(f"This is not a{'n' if row['role'] == 'admin' else ''} {expected_role} account. "
                        "Please choose the correct portal.")
    return User(row["id"], row["name"], row["email"], row["role"])
