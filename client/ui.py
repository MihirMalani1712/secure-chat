"""
Terminal UI -- parsing user input into protocol messages and formatting
incoming messages for display.
"""

import os
import sys
from datetime import datetime

from shared.protocol import MsgType, build_message

# ANSI colour codes for terminal output
_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_GREEN = "\033[32m"
_CYAN = "\033[36m"
_YELLOW = "\033[33m"
_RED = "\033[31m"
_MAGENTA = "\033[35m"


def parse_input(line: str) -> dict | None:
    """Convert a user-typed line into a protocol message dict."""
    line = line.strip()
    if not line:
        return None

    if line.startswith("/"):
        parts = line[1:].split(None, 1)
        cmd = parts[0].lower() if parts else ""
        args = parts[1] if len(parts) > 1 else ""

        if cmd == "msg":
            msg_parts = args.split(None, 1)
            if len(msg_parts) < 2:
                print(f"{_RED}Usage: /msg <user> <message>{_RESET}")
                return None
            return build_message(
                MsgType.PRIVATE_MSG,
                {"to": msg_parts[0], "text": msg_parts[1]},
            )

        if cmd == "sendfile":
            file_parts = args.split(None, 1)
            if len(file_parts) < 2:
                print(f"{_RED}Usage: /sendfile <user> <filepath>{_RESET}")
                return None
            return {
                "_local_cmd": "sendfile",
                "to": file_parts[0],
                "path": file_parts[1],
            }

        if cmd == "accept":
            return {"_local_cmd": "accept", "transfer_id": args.strip()}

        if cmd == "reject":
            return {"_local_cmd": "reject", "transfer_id": args.strip()}

        return build_message(MsgType.CMD, {"cmd": cmd, "args": args})

    # Regular chat message
    return build_message(MsgType.CHAT_MSG, {"text": line})


def display_message(msg: dict) -> None:
    """Pretty-print an incoming server message."""
    msg_type = msg.get("type", "")
    payload = msg.get("payload", {})
    sender = msg.get("from", "")
    ts = msg.get("timestamp", "")

    time_str = ""
    if ts:
        try:
            dt = datetime.fromisoformat(ts)
            time_str = dt.strftime("%H:%M")
        except ValueError:
            time_str = ""

    prefix = f"{_DIM}{time_str}{_RESET} " if time_str else ""

    if msg_type == MsgType.CHAT_MSG:
        room = payload.get("room", "")
        text = payload.get("text", "")
        print(f"{prefix}{_CYAN}{room}{_RESET} {_BOLD}{sender}{_RESET}: {text}")

    elif msg_type == MsgType.PRIVATE_MSG:
        text = payload.get("text", "")
        print(f"{prefix}{_MAGENTA}[PM from {sender}]{_RESET}: {text}")

    elif msg_type == MsgType.SYS:
        text = payload.get("text", "")
        print(f"{prefix}{_YELLOW}* {text}{_RESET}")

    elif msg_type == MsgType.CMD_RESPONSE:
        text = payload.get("text", "")
        print(f"{_GREEN}{text}{_RESET}")

    elif msg_type == MsgType.ERROR:
        text = payload.get("text", "")
        print(f"{_RED}[ERROR] {text}{_RESET}")

    elif msg_type == MsgType.AUTH_RESPONSE:
        ok = payload.get("success", False)
        text = payload.get("text", "")
        colour = _GREEN if ok else _RED
        print(f"{colour}{text}{_RESET}")

    elif msg_type == MsgType.FILE_REQ:
        fname = payload.get("filename", "")
        fsize = payload.get("filesize", 0)
        from_user = payload.get("from", sender)
        tid = payload.get("transfer_id", "")
        size_kb = fsize / 1024
        print(
            f"{_YELLOW}* {from_user} wants to send you '{fname}' "
            f"({size_kb:.1f} KB){_RESET}"
        )
        print(f"  Type /accept {tid}  or  /reject {tid}")

    elif msg_type == MsgType.FILE_ACCEPT:
        print(f"{_GREEN}* File transfer accepted. Sending...{_RESET}")

    elif msg_type == MsgType.FILE_REJECT:
        print(f"{_RED}* File transfer rejected.{_RESET}")

    elif msg_type == MsgType.FILE_DATA:
        pass  # handled silently by the client receiver

    elif msg_type == MsgType.FILE_DONE:
        print(f"{_YELLOW}* File transfer complete. Verifying...{_RESET}")

    elif msg_type == MsgType.FILE_ACK:
        status = payload.get("status", "")
        colour = _GREEN if "completed" in status else _RED
        print(f"{colour}* File transfer: {status}{_RESET}")

    else:
        print(f"{_DIM}[{msg_type}] {payload}{_RESET}")


def prompt_auth() -> dict:
    """Prompt the user to register or login."""
    print(f"\n{_BOLD}=== SecureChat ==={_RESET}")
    print("1) Register")
    print("2) Login")
    while True:
        choice = input("Choose [1/2]: ").strip()
        if choice in ("1", "2"):
            break
        print("Please enter 1 or 2.")

    username = input("Username: ").strip()
    password = input("Password: ").strip()

    msg_type = MsgType.AUTH_REGISTER if choice == "1" else MsgType.AUTH_LOGIN
    return build_message(msg_type, {"username": username, "password": password})
