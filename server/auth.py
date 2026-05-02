"""
Authentication module -- registration, login, password hashing, sessions.

Passwords are stored as bcrypt hashes. Session tokens are random hex strings
issued on successful login and checked on every subsequent request.
"""

import hashlib
import json
import os
import secrets
import threading

import bcrypt

from server.config import USERS_FILE


class AuthManager:
    def __init__(self, users_file: str = USERS_FILE):
        self._users_file = users_file
        self._lock = threading.Lock()
        self._users: dict[str, str] = {}  # username -> bcrypt hash
        self._sessions: dict[str, str] = {}  # token -> username
        self._load()

    # -- public api --

    def register(self, username: str, password: str) -> tuple[bool, str]:
        username = username.strip()
        if not username or not password:
            return False, "Username and password cannot be empty."
        if len(username) > 32 or len(password) > 128:
            return False, "Username max 32 chars, password max 128 chars."
        if not username.isalnum():
            return False, "Username must be alphanumeric."
        with self._lock:
            if username in self._users:
                return False, "Username already exists."
            hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
            self._users[username] = hashed.decode("utf-8")
            self._save()
        return True, "Registration successful."

    def login(self, username: str, password: str) -> tuple[bool, str, str]:
        """Returns (success, message, token)."""
        with self._lock:
            stored_hash = self._users.get(username)
        if stored_hash is None:
            return False, "Invalid username or password.", ""
        if not bcrypt.checkpw(password.encode("utf-8"),
                              stored_hash.encode("utf-8")):
            return False, "Invalid username or password.", ""
        token = secrets.token_hex(32)
        with self._lock:
            self._sessions[token] = username
        return True, "Login successful.", token

    def validate_session(self, token: str) -> str | None:
        with self._lock:
            return self._sessions.get(token)

    def logout(self, token: str) -> None:
        with self._lock:
            self._sessions.pop(token, None)

    # -- persistence --

    def _load(self) -> None:
        if os.path.exists(self._users_file):
            with open(self._users_file, "r") as f:
                self._users = json.load(f)

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self._users_file), exist_ok=True)
        with open(self._users_file, "w") as f:
            json.dump(self._users, f, indent=2)
