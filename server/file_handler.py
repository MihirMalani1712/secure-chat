"""
File transfer handler -- manages chunked file relay between two clients.

The server acts as a relay: sender streams file chunks to the server, which
forwards them to the recipient.  SHA-256 integrity is verified at the end.
"""

import hashlib
import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor

from shared.protocol import (
    MsgType, build_message, send_message, recv_message,
    FILE_CHUNK_SIZE,
)
from server.config import MAX_FILE_SIZE, FILE_TRANSFER_THREADS, DOWNLOAD_DIR
from server.ipc import MessageBus

log = logging.getLogger(__name__)


class FileTransferManager:
    def __init__(self, bus: MessageBus):
        self._bus = bus
        self._pool = ThreadPoolExecutor(
            max_workers=FILE_TRANSFER_THREADS,
            thread_name_prefix="file-xfer",
        )
        self._pending: dict[str, dict] = {}  # transfer_id -> metadata
        self._lock = threading.Lock()
        # sender_socket / recipient_socket registered externally
        self._sockets: dict[str, object] = {}

    def register_socket(self, username: str, sock) -> None:
        with self._lock:
            self._sockets[username] = sock

    def unregister_socket(self, username: str) -> None:
        with self._lock:
            self._sockets.pop(username, None)

    def request_transfer(self, sender: str, recipient: str,
                         filename: str, filesize: int,
                         checksum: str) -> str:
        if filesize > MAX_FILE_SIZE:
            return f"File too large. Maximum is {MAX_FILE_SIZE // (1024*1024)} MB."

        transfer_id = f"{sender}_{recipient}_{filename}"
        with self._lock:
            self._pending[transfer_id] = {
                "sender": sender,
                "recipient": recipient,
                "filename": filename,
                "filesize": filesize,
                "checksum": checksum,
            }

        msg = build_message(
            MsgType.FILE_REQ,
            {
                "transfer_id": transfer_id,
                "filename": filename,
                "filesize": filesize,
                "from": sender,
            },
            sender=sender,
            recipient=recipient,
        )
        self._bus.enqueue(recipient, msg)
        return f"File transfer request sent to {recipient}."

    def accept_transfer(self, transfer_id: str) -> None:
        with self._lock:
            meta = self._pending.get(transfer_id)
        if meta is None:
            return

        sender_msg = build_message(
            MsgType.FILE_ACCEPT,
            {"transfer_id": transfer_id},
            sender=meta["recipient"],
            recipient=meta["sender"],
        )
        self._bus.enqueue(meta["sender"], sender_msg)

    def reject_transfer(self, transfer_id: str) -> None:
        with self._lock:
            meta = self._pending.pop(transfer_id, None)
        if meta is None:
            return

        sender_msg = build_message(
            MsgType.FILE_REJECT,
            {"transfer_id": transfer_id},
            sender=meta["recipient"],
            recipient=meta["sender"],
        )
        self._bus.enqueue(meta["sender"], sender_msg)

    def handle_file_data(self, transfer_id: str, chunk_index: int,
                         data_b64: str) -> None:
        """Forward a file chunk from sender to recipient via the message bus."""
        with self._lock:
            meta = self._pending.get(transfer_id)
        if meta is None:
            return

        msg = build_message(
            MsgType.FILE_DATA,
            {
                "transfer_id": transfer_id,
                "chunk_index": chunk_index,
                "data": data_b64,
            },
            sender=meta["sender"],
            recipient=meta["recipient"],
        )
        self._bus.enqueue(meta["recipient"], msg)

    def handle_file_done(self, transfer_id: str, checksum: str) -> None:
        """Sender signals transfer complete. Notify recipient to verify."""
        with self._lock:
            meta = self._pending.get(transfer_id)
        if meta is None:
            return

        msg = build_message(
            MsgType.FILE_DONE,
            {
                "transfer_id": transfer_id,
                "checksum": checksum,
            },
            sender=meta["sender"],
            recipient=meta["recipient"],
        )
        self._bus.enqueue(meta["recipient"], msg)

    def confirm_transfer(self, transfer_id: str, success: bool) -> None:
        with self._lock:
            meta = self._pending.pop(transfer_id, None)
        if meta is None:
            return

        status = "completed" if success else "failed (integrity check)"
        ack = build_message(
            MsgType.FILE_ACK,
            {"transfer_id": transfer_id, "status": status},
        )
        self._bus.enqueue(meta["sender"], ack)
        self._bus.enqueue(meta["recipient"], ack)
        log.info("File transfer %s %s", transfer_id, status)

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False)
