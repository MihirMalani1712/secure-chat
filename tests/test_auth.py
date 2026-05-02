"""Unit tests for the authentication module."""

import json
import os
import tempfile

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "deps"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from server.auth import AuthManager


class TestAuthManager:
    def setup_method(self):
        self._tmpdir = tempfile.mkdtemp()
        self._users_file = os.path.join(self._tmpdir, "users.json")
        self.auth = AuthManager(users_file=self._users_file)

    def test_register_success(self):
        ok, msg = self.auth.register("alice", "secret123")
        assert ok is True
        assert "successful" in msg.lower()
        assert os.path.exists(self._users_file)

    def test_register_duplicate(self):
        self.auth.register("alice", "secret123")
        ok, msg = self.auth.register("alice", "other")
        assert ok is False
        assert "exists" in msg.lower()

    def test_register_empty_username(self):
        ok, msg = self.auth.register("", "pass")
        assert ok is False

    def test_register_non_alphanumeric(self):
        ok, msg = self.auth.register("alice!", "pass")
        assert ok is False
        assert "alphanumeric" in msg.lower()

    def test_login_success(self):
        self.auth.register("bob", "mypassword")
        ok, msg, token = self.auth.login("bob", "mypassword")
        assert ok is True
        assert token != ""

    def test_login_wrong_password(self):
        self.auth.register("bob", "mypassword")
        ok, msg, token = self.auth.login("bob", "wrong")
        assert ok is False
        assert token == ""

    def test_login_nonexistent_user(self):
        ok, msg, token = self.auth.login("ghost", "pass")
        assert ok is False

    def test_session_validation(self):
        self.auth.register("carol", "pass")
        ok, _, token = self.auth.login("carol", "pass")
        assert ok
        assert self.auth.validate_session(token) == "carol"

    def test_logout(self):
        self.auth.register("dave", "pass")
        _, _, token = self.auth.login("dave", "pass")
        self.auth.logout(token)
        assert self.auth.validate_session(token) is None

    def test_password_hashed_not_plaintext(self):
        self.auth.register("eve", "topsecret")
        with open(self._users_file) as f:
            data = json.load(f)
        stored = data["eve"]
        assert stored != "topsecret"
        assert stored.startswith("$2")  # bcrypt hash prefix

    def test_persistence_across_instances(self):
        self.auth.register("frank", "pass")
        auth2 = AuthManager(users_file=self._users_file)
        ok, _, _ = auth2.login("frank", "pass")
        assert ok is True
