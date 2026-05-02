"""
Wire protocol for SecureChat.

All messages are length-prefixed JSON payloads sent over TLS sockets.
Header: 4-byte big-endian unsigned int indicating payload length.
Payload: UTF-8 encoded JSON (or raw bytes for FILE_DATA chunks).
"""

import json
import struct
from datetime import datetime, timezone
from enum import Enum

HEADER_SIZE = 4
MAX_PAYLOAD_SIZE = 64 * 1024 * 1024  # 64 MB hard limit
FILE_CHUNK_SIZE = 8192  # 8 KB per file chunk


class MsgType(str, Enum):
    AUTH_REGISTER = "AUTH_REGISTER"
    AUTH_LOGIN = "AUTH_LOGIN"
    AUTH_RESPONSE = "AUTH_RESPONSE"
    CHAT_MSG = "CHAT_MSG"
    PRIVATE_MSG = "PRIVATE_MSG"
    CMD = "CMD"
    CMD_RESPONSE = "CMD_RESPONSE"
    FILE_REQ = "FILE_REQ"
    FILE_ACCEPT = "FILE_ACCEPT"
    FILE_REJECT = "FILE_REJECT"
    FILE_DATA = "FILE_DATA"
    FILE_DONE = "FILE_DONE"
    FILE_ACK = "FILE_ACK"
    SYS = "SYS"
    ERROR = "ERROR"


def build_message(msg_type: str, payload: dict, sender: str = "",
                  recipient: str = "") -> dict:
    return {
        "type": msg_type,
        "from": sender,
        "to": recipient,
        "payload": payload,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def send_message(sock, message: dict) -> None:
    """Length-prefix and send a JSON message over a socket."""
    data = json.dumps(message).encode("utf-8")
    header = struct.pack("!I", len(data))
    sock.sendall(header + data)


def recv_message(sock) -> dict | None:
    """Receive a length-prefixed JSON message from a socket."""
    header = _recv_exact(sock, HEADER_SIZE)
    if header is None:
        return None
    (length,) = struct.unpack("!I", header)
    if length > MAX_PAYLOAD_SIZE:
        raise ValueError(f"Payload too large: {length} bytes")
    data = _recv_exact(sock, length)
    if data is None:
        return None
    return json.loads(data.decode("utf-8"))


def send_raw(sock, data: bytes) -> None:
    """Send raw bytes with a length prefix (used for file chunks)."""
    header = struct.pack("!I", len(data))
    sock.sendall(header + data)


def recv_raw(sock) -> bytes | None:
    """Receive raw length-prefixed bytes."""
    header = _recv_exact(sock, HEADER_SIZE)
    if header is None:
        return None
    (length,) = struct.unpack("!I", header)
    if length > MAX_PAYLOAD_SIZE:
        raise ValueError(f"Payload too large: {length} bytes")
    return _recv_exact(sock, length)


def _recv_exact(sock, n: int) -> bytes | None:
    """Read exactly n bytes from the socket, or return None on disconnect."""
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf.extend(chunk)
    return bytes(buf)
