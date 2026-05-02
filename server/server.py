"""
SecureChat Server -- TLS-encrypted multi-client chat server.

Entry point: run this module directly to start the server.
  python -m server.server
"""

import logging
import os
import signal
import socket
import ssl
import sys
import threading
import time

from shared.protocol import MsgType, build_message, send_message, recv_message
from server.config import (
    HOST, PORT, CERT_FILE, KEY_FILE, DEFAULT_ROOM,
    MAX_MESSAGES_PER_SECOND, RATE_LIMIT_WINDOW, USERS_FILE,
)
from server.auth import AuthManager
from server.ipc import SharedState, MessageBus
from server.room_manager import RoomManager
from server.file_handler import FileTransferManager
from server.router import Router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("server")


class SecureChatServer:
    def __init__(
        self,
        host: str = HOST,
        port: int = PORT,
        *,
        users_file: str | None = None,
    ):
        self._host = host
        self._port = port
        self._auth = AuthManager(
            users_file if users_file is not None else USERS_FILE
        )
        self._state = SharedState()
        self._bus = MessageBus()
        self._rooms = RoomManager(self._state, self._bus)
        self._files = FileTransferManager(self._bus)
        self._router = Router(self._state, self._bus, self._rooms, self._files)
        self._running = False
        self._server_sock: socket.socket | None = None

    def start(self) -> None:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(CERT_FILE, KEY_FILE)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2

        raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        raw.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        raw.bind((self._host, self._port))
        raw.listen()
        self._server_sock = ctx.wrap_socket(raw, server_side=True)
        self._running = True

        log.info("SecureChat server listening on %s:%d (TLS)",
                 self._host, self._port)

        try:
            while self._running:
                try:
                    client_sock, addr = self._server_sock.accept()
                    log.info("Connection from %s:%d", *addr)
                    t = threading.Thread(
                        target=self._handle_client,
                        args=(client_sock, addr),
                        daemon=True,
                    )
                    t.start()
                except ssl.SSLError as e:
                    log.warning("TLS handshake failed: %s", e)
                except OSError:
                    break
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        self._running = False
        self._files.shutdown()
        self._state.cleanup()
        if self._server_sock:
            try:
                self._server_sock.close()
            except OSError:
                pass
        log.info("Server shut down.")

    # -- client lifecycle --

    def _handle_client(self, sock, addr) -> None:
        username = None
        try:
            username = self._authenticate(sock)
            if username is None:
                return

            addr_str = f"{addr[0]}:{addr[1]}"
            self._state.add_user(username, addr_str)
            client_queue = self._bus.register(username)
            self._files.register_socket(username, sock)
            log.info("User '%s' authenticated from %s", username, addr_str)

            welcome = build_message(
                MsgType.SYS,
                {"text": f"Welcome, {username}! You are in {DEFAULT_ROOM}. "
                         "Type /help for commands."},
            )
            send_message(sock, welcome)

            self._rooms._notify_room(
                DEFAULT_ROOM, f"{username} is now online.", exclude=username
            )

            # Two threads: one reads from socket, one writes from queue
            writer_stop = threading.Event()
            writer = threading.Thread(
                target=self._writer_loop,
                args=(sock, username, writer_stop),
                daemon=True,
            )
            writer.start()
            self._reader_loop(sock, username)
            writer_stop.set()
            writer.join(timeout=2)

        except (ConnectionResetError, BrokenPipeError, OSError) as e:
            log.info("Client disconnected: %s", e)
        finally:
            if username:
                room = self._state.get_user_room(username)
                self._state.remove_user(username)
                self._bus.unregister(username)
                self._files.unregister_socket(username)
                if room:
                    self._rooms._notify_room(
                        room, f"{username} has gone offline."
                    )
                log.info("User '%s' disconnected.", username)
            try:
                sock.close()
            except OSError:
                pass

    def _authenticate(self, sock) -> str | None:
        """Run the auth handshake. Returns username on success, None on failure."""
        max_attempts = 3
        for _ in range(max_attempts):
            msg = recv_message(sock)
            if msg is None:
                return None
            msg_type = msg.get("type")
            payload = msg.get("payload", {})
            uname = payload.get("username", "")
            passwd = payload.get("password", "")

            if msg_type == MsgType.AUTH_REGISTER:
                ok, text = self._auth.register(uname, passwd)
                resp = build_message(
                    MsgType.AUTH_RESPONSE,
                    {"success": ok, "text": text},
                )
                send_message(sock, resp)
                if ok:
                    return uname

            elif msg_type == MsgType.AUTH_LOGIN:
                ok, text, token = self._auth.login(uname, passwd)
                if ok and self._state.is_online(uname):
                    ok = False
                    text = "User already logged in from another session."
                    token = ""
                resp = build_message(
                    MsgType.AUTH_RESPONSE,
                    {"success": ok, "text": text, "token": token},
                )
                send_message(sock, resp)
                if ok:
                    return uname
            else:
                err = build_message(
                    MsgType.ERROR,
                    {"text": "Please register or login first."},
                )
                send_message(sock, err)
        return None

    # Rate limiter state per user
    _rate_counters: dict[str, list[float]] = {}
    _rate_lock = threading.Lock()

    def _check_rate_limit(self, username: str) -> bool:
        now = time.monotonic()
        with self._rate_lock:
            timestamps = self._rate_counters.setdefault(username, [])
            timestamps[:] = [t for t in timestamps
                             if now - t < RATE_LIMIT_WINDOW]
            if len(timestamps) >= MAX_MESSAGES_PER_SECOND:
                return False
            timestamps.append(now)
            return True

    def _reader_loop(self, sock, username: str) -> None:
        while self._running:
            msg = recv_message(sock)
            if msg is None:
                break
            if msg.get("type") == MsgType.CMD:
                cmd = msg.get("payload", {}).get("cmd", "")
                if cmd == "quit":
                    farewell = build_message(MsgType.SYS,
                                             {"text": "Goodbye!"})
                    send_message(sock, farewell)
                    break

            if not self._check_rate_limit(username):
                err = build_message(
                    MsgType.ERROR,
                    {"text": "Rate limit exceeded. Slow down."},
                )
                send_message(sock, err)
                continue

            response = self._router.route(username, msg)
            if response:
                send_message(sock, response)

    def _writer_loop(self, sock, username: str,
                     stop: threading.Event) -> None:
        while not stop.is_set():
            msg = self._bus.dequeue(username, timeout=0.2)
            if msg:
                try:
                    send_message(sock, msg)
                except (BrokenPipeError, OSError):
                    break


def main():
    if not os.path.exists(CERT_FILE) or not os.path.exists(KEY_FILE):
        log.error(
            "TLS certificate not found. Run generate_certs.sh first.\n"
            "  Expected: %s\n            %s", CERT_FILE, KEY_FILE
        )
        sys.exit(1)

    server = SecureChatServer()
    def _sig_handler(sig, frame):
        log.info("Received signal %s, shutting down...", sig)
        server.shutdown()
    signal.signal(signal.SIGINT, _sig_handler)
    signal.signal(signal.SIGTERM, _sig_handler)
    server.start()


if __name__ == "__main__":
    main()
