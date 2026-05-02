"""
SecureChat Client -- connects to the server over TLS, handles user I/O.

Entry point: python -m client.client [--host HOST] [--port PORT]
"""

import argparse
import os
import socket
import ssl
import sys
import threading

from shared.protocol import (
    MsgType, build_message, send_message, recv_message,
)
from client.ui import parse_input, display_message, prompt_auth
from client.file_client import prepare_file, FileReceiver

DOWNLOAD_DIR = os.path.join(os.path.expanduser("~"), "securechat_downloads")


class SecureChatClient:
    def __init__(self, host: str, port: int):
        self._host = host
        self._port = port
        self._sock: ssl.SSLSocket | None = None
        self._running = False
        self._file_receivers: dict[str, FileReceiver] = {}
        self._pending_send: dict[str, list[str]] = {}

    def connect(self) -> None:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE  # self-signed certs
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2

        raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock = ctx.wrap_socket(raw, server_hostname=self._host)
        self._sock.connect((self._host, self._port))
        self._running = True

    def authenticate(self) -> bool:
        max_attempts = 3
        for _ in range(max_attempts):
            auth_msg = prompt_auth()
            send_message(self._sock, auth_msg)
            resp = recv_message(self._sock)
            if resp is None:
                print("Server closed the connection.")
                return False
            display_message(resp)
            if resp.get("payload", {}).get("success"):
                return True
        print("Authentication failed after multiple attempts.")
        return False

    def run(self) -> None:
        listener = threading.Thread(target=self._recv_loop, daemon=True)
        listener.start()

        try:
            while self._running:
                try:
                    line = input("")
                except EOFError:
                    break

                parsed = parse_input(line)
                if parsed is None:
                    continue

                # Local commands that need client-side processing
                if isinstance(parsed, dict) and "_local_cmd" in parsed:
                    self._handle_local_cmd(parsed)
                    continue

                send_message(self._sock, parsed)

                if (parsed.get("type") == MsgType.CMD
                        and parsed.get("payload", {}).get("cmd") == "quit"):
                    break
        except (KeyboardInterrupt, BrokenPipeError):
            pass
        finally:
            self._running = False
            if self._sock:
                try:
                    self._sock.close()
                except OSError:
                    pass
            print("\nDisconnected.")

    def _recv_loop(self) -> None:
        while self._running:
            try:
                msg = recv_message(self._sock)
            except (OSError, ValueError):
                break
            if msg is None:
                break

            msg_type = msg.get("type", "")

            # Intercept file transfer messages for client-side processing
            if msg_type == MsgType.FILE_ACCEPT:
                self._start_sending_file(msg)
            elif msg_type == MsgType.FILE_DATA:
                self._receive_chunk(msg)
            elif msg_type == MsgType.FILE_DONE:
                self._finalize_receive(msg)
            else:
                display_message(msg)

        self._running = False

    # -- local command handling --

    def _handle_local_cmd(self, parsed: dict) -> None:
        cmd = parsed["_local_cmd"]

        if cmd == "sendfile":
            self._initiate_file_send(parsed["to"], parsed["path"])
        elif cmd == "accept":
            tid = parsed.get("transfer_id", "")
            msg = build_message(MsgType.FILE_ACCEPT,
                                {"transfer_id": tid})
            send_message(self._sock, msg)
        elif cmd == "reject":
            tid = parsed.get("transfer_id", "")
            msg = build_message(MsgType.FILE_REJECT,
                                {"transfer_id": tid})
            send_message(self._sock, msg)

    def _initiate_file_send(self, recipient: str, filepath: str) -> None:
        try:
            filename, filesize, checksum, chunks = prepare_file(filepath)
        except FileNotFoundError as e:
            print(f"\033[31m{e}\033[0m")
            return

        # Build a transfer request
        msg = build_message(
            MsgType.FILE_REQ,
            {
                "to": recipient,
                "filename": filename,
                "filesize": filesize,
                "checksum": checksum,
            },
        )
        send_message(self._sock, msg)

        transfer_id = f"_pending_{recipient}_{filename}"
        self._pending_send[transfer_id] = chunks
        self._pending_send[f"_meta_{transfer_id}"] = checksum
        print(f"\033[33m* Waiting for {recipient} to accept...\033[0m")

    def _start_sending_file(self, msg: dict) -> None:
        """Recipient accepted; begin streaming chunks."""
        display_message(msg)
        payload = msg.get("payload", {})
        tid = payload.get("transfer_id", "")

        # Find matching pending send by recipient username from transfer_id
        # transfer_id format: sender_recipient_filename
        matching_key = None
        for key in list(self._pending_send.keys()):
            if key.startswith("_pending_") and not key.startswith("_meta_"):
                parts = key.replace("_pending_", "")
                if tid.endswith(parts.split("_", 1)[1] if "_" in parts else ""):
                    matching_key = key
                    break

        # Fallback: find any pending send
        if matching_key is None:
            for key in list(self._pending_send.keys()):
                if key.startswith("_pending_"):
                    matching_key = key
                    break

        if matching_key is None:
            return

        chunks = self._pending_send.pop(matching_key)
        checksum = self._pending_send.pop(f"_meta_{matching_key}", "")

        total = len(chunks)
        for i, chunk_b64 in enumerate(chunks):
            data_msg = build_message(
                MsgType.FILE_DATA,
                {
                    "transfer_id": tid,
                    "chunk_index": i,
                    "data": chunk_b64,
                },
            )
            send_message(self._sock, data_msg)
            pct = (i + 1) / total * 100
            print(f"\r\033[33mSending: {pct:.0f}%\033[0m", end="", flush=True)

        print()
        done_msg = build_message(
            MsgType.FILE_DONE,
            {"transfer_id": tid, "checksum": checksum},
        )
        send_message(self._sock, done_msg)

    def _receive_chunk(self, msg: dict) -> None:
        payload = msg.get("payload", {})
        tid = payload.get("transfer_id", "")
        idx = payload.get("chunk_index", 0)
        data = payload.get("data", "")

        if tid not in self._file_receivers:
            # Auto-create receiver (metadata was in the FILE_REQ)
            self._file_receivers[tid] = FileReceiver(
                filename=tid.rsplit("_", 1)[-1],
                expected_size=0,
            )
        self._file_receivers[tid].add_chunk(idx, data)

    def _finalize_receive(self, msg: dict) -> None:
        display_message(msg)
        payload = msg.get("payload", {})
        tid = payload.get("transfer_id", "")
        checksum = payload.get("checksum", "")

        receiver = self._file_receivers.pop(tid, None)
        if receiver is None:
            return

        if receiver.verify(checksum):
            path = receiver.save(DOWNLOAD_DIR)
            ack = build_message(
                MsgType.FILE_ACK,
                {"transfer_id": tid, "status": "completed"},
            )
            send_message(self._sock, ack)
            print(f"\033[32m* File saved to {path}\033[0m")
        else:
            ack = build_message(
                MsgType.FILE_ACK,
                {"transfer_id": tid, "status": "failed (integrity check)"},
            )
            send_message(self._sock, ack)
            print("\033[31m* File integrity check FAILED.\033[0m")


def main():
    parser = argparse.ArgumentParser(description="SecureChat Client")
    parser.add_argument("--host", default="127.0.0.1",
                        help="Server hostname (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=9443,
                        help="Server port (default: 9443)")
    args = parser.parse_args()

    client = SecureChatClient(args.host, args.port)
    try:
        client.connect()
        print(f"Connected to {args.host}:{args.port} (TLS)")
        if client.authenticate():
            client.run()
    except ConnectionRefusedError:
        print(f"Cannot connect to {args.host}:{args.port}. "
              "Is the server running?")
    except ssl.SSLError as e:
        print(f"TLS error: {e}")


if __name__ == "__main__":
    main()
