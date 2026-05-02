"""
Integration test -- starts a real TLS server and connects two clients,
exercising auth, chat, private messaging, and room operations.
"""

import os
import socket
import ssl
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "deps"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.protocol import MsgType, build_message, send_message, recv_message
from server.config import CERT_FILE, KEY_FILE
from server.server import SecureChatServer

SERVER_HOST = "127.0.0.1"
SERVER_PORT = 19443  # different port to avoid conflicts


def _make_client_socket() -> ssl.SSLSocket:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock = ctx.wrap_socket(raw, server_hostname=SERVER_HOST)
    sock.connect((SERVER_HOST, SERVER_PORT))
    return sock


def _register_and_login(sock, username: str, password: str) -> bool:
    msg = build_message(MsgType.AUTH_REGISTER,
                        {"username": username, "password": password})
    send_message(sock, msg)
    resp = recv_message(sock)
    return resp and resp.get("payload", {}).get("success", False)


def _send_cmd(sock, cmd: str, args: str = "") -> dict:
    msg = build_message(MsgType.CMD, {"cmd": cmd, "args": args})
    send_message(sock, msg)
    return recv_message(sock)


class TestIntegration:
    @classmethod
    def setup_class(cls):
        cls._auth_dir = tempfile.mkdtemp()
        cls._users_file = os.path.join(cls._auth_dir, "users.json")
        cls.server = SecureChatServer(
            host=SERVER_HOST,
            port=SERVER_PORT,
            users_file=cls._users_file,
        )
        cls._thread = threading.Thread(target=cls.server.start, daemon=True)
        cls._thread.start()
        time.sleep(1.0)  # let server bind

    @classmethod
    def teardown_class(cls):
        cls.server.shutdown()

    def test_register_and_chat(self):
        sock_a = _make_client_socket()
        sock_b = _make_client_socket()

        assert _register_and_login(sock_a, "intAlice", "pass1")
        welcome_a = recv_message(sock_a)  # welcome message
        assert "Welcome" in welcome_a["payload"]["text"]

        assert _register_and_login(sock_b, "intBob", "pass2")
        welcome_b = recv_message(sock_b)
        assert "Welcome" in welcome_b["payload"]["text"]

        # Bob should get notification that intBob joined (or intAlice was already there)
        # Give the writer thread time to deliver
        time.sleep(0.3)

        # Alice sends a chat message
        chat = build_message(MsgType.CHAT_MSG, {"text": "Hello from Alice!"})
        send_message(sock_a, chat)
        time.sleep(0.3)

        # Bob should receive it
        msg = recv_message(sock_b)
        assert msg is not None
        assert msg["payload"]["text"] == "Hello from Alice!"

        sock_a.close()
        sock_b.close()

    def test_private_message(self):
        sock_a = _make_client_socket()
        sock_b = _make_client_socket()

        assert _register_and_login(sock_a, "pmAlice", "pass")
        recv_message(sock_a)  # welcome
        assert _register_and_login(sock_b, "pmBob", "pass")
        recv_message(sock_b)  # welcome
        time.sleep(0.3)

        # Drain any join notifications on sock_a
        sock_a.settimeout(0.3)
        try:
            while True:
                recv_message(sock_a)
        except (socket.timeout, OSError):
            pass
        sock_a.settimeout(None)

        pm = build_message(MsgType.PRIVATE_MSG,
                           {"to": "pmBob", "text": "secret stuff"})
        send_message(sock_a, pm)

        # Alice gets a confirmation
        resp = recv_message(sock_a)
        assert resp is not None

        time.sleep(0.3)
        msg = recv_message(sock_b)
        assert msg is not None
        assert msg["payload"]["text"] == "secret stuff"

        sock_a.close()
        sock_b.close()

    def test_room_operations(self):
        sock = _make_client_socket()
        assert _register_and_login(sock, "roomUser", "pass")
        recv_message(sock)  # welcome

        resp = _send_cmd(sock, "create", "testroom")
        assert "created" in resp["payload"]["text"].lower()

        resp = _send_cmd(sock, "join", "testroom")
        assert "joined" in resp["payload"]["text"].lower()

        resp = _send_cmd(sock, "list")
        assert "#testroom" in resp["payload"]["text"]

        resp = _send_cmd(sock, "who")
        assert "roomUser" in resp["payload"]["text"]

        resp = _send_cmd(sock, "leave")
        assert "left" in resp["payload"]["text"].lower()

        sock.close()
