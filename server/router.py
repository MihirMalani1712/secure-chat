"""
Message router -- dispatches incoming client messages to the appropriate
handler (room manager, file handler, private message delivery, or command
processing).
"""

import logging

from shared.protocol import MsgType, build_message
from server.ipc import SharedState, MessageBus
from server.room_manager import RoomManager
from server.file_handler import FileTransferManager

log = logging.getLogger(__name__)


class Router:
    def __init__(self, state: SharedState, bus: MessageBus,
                 rooms: RoomManager, files: FileTransferManager):
        self._state = state
        self._bus = bus
        self._rooms = rooms
        self._files = files

    def route(self, username: str, message: dict) -> dict | None:
        """
        Process an incoming message and return an optional direct response.
        Side effects (broadcasts, file relay) happen through the MessageBus.
        """
        msg_type = message.get("type")
        payload = message.get("payload", {})

        if msg_type == MsgType.CHAT_MSG:
            return self._handle_chat(username, payload)
        elif msg_type == MsgType.PRIVATE_MSG:
            return self._handle_private(username, payload)
        elif msg_type == MsgType.CMD:
            return self._handle_command(username, payload)
        elif msg_type == MsgType.FILE_REQ:
            return self._handle_file_req(username, payload)
        elif msg_type == MsgType.FILE_ACCEPT:
            return self._handle_file_accept(payload)
        elif msg_type == MsgType.FILE_REJECT:
            return self._handle_file_reject(payload)
        elif msg_type == MsgType.FILE_DATA:
            return self._handle_file_data(payload)
        elif msg_type == MsgType.FILE_DONE:
            return self._handle_file_done(payload)
        elif msg_type == MsgType.FILE_ACK:
            return self._handle_file_ack(payload)
        else:
            return build_message(MsgType.ERROR,
                                {"text": f"Unknown message type: {msg_type}"})

    # -- chat --

    def _handle_chat(self, username: str, payload: dict) -> None:
        text = payload.get("text", "").strip()
        if text:
            self._rooms.broadcast_to_room(username, text)
        return None

    def _handle_private(self, username: str, payload: dict) -> dict | None:
        target = payload.get("to", "").strip()
        text = payload.get("text", "").strip()
        if not target or not text:
            return build_message(MsgType.ERROR,
                                {"text": "Usage: /msg <user> <message>"})
        if not self._state.is_online(target):
            return build_message(MsgType.ERROR,
                                {"text": f"User '{target}' is not online."})

        msg = build_message(MsgType.PRIVATE_MSG,
                            {"text": text}, sender=username, recipient=target)
        self._bus.enqueue(target, msg)
        return build_message(MsgType.SYS,
                             {"text": f"[PM to {target}]: {text}"})

    # -- commands --

    def _handle_command(self, username: str, payload: dict) -> dict | None:
        cmd = payload.get("cmd", "").strip().lower()
        args = payload.get("args", "").strip()

        if cmd == "create":
            text = self._rooms.create_room(args, username)
        elif cmd == "join":
            text = self._rooms.join_room(username, args)
        elif cmd == "leave":
            text = self._rooms.leave_room(username)
        elif cmd == "list":
            text = self._rooms.list_rooms()
        elif cmd == "who":
            text = self._rooms.who(username)
        elif cmd == "online":
            users = self._state.list_online_users()
            text = f"Online ({len(users)}): {', '.join(users)}"
        elif cmd == "help":
            text = (
                "Commands:\n"
                "  /create <room>       Create a new chatroom\n"
                "  /join <room>         Join a chatroom\n"
                "  /leave               Leave current room (back to #general)\n"
                "  /list                List all rooms\n"
                "  /who                 List users in current room\n"
                "  /online              List all online users\n"
                "  /msg <user> <text>   Send a private message\n"
                "  /sendfile <user> <path>  Send a file\n"
                "  /help                Show this help\n"
                "  /quit                Disconnect"
            )
        else:
            text = f"Unknown command: /{cmd}. Type /help for help."

        return build_message(MsgType.CMD_RESPONSE, {"text": text})

    # -- file transfer --

    def _handle_file_req(self, username: str, payload: dict) -> dict | None:
        recipient = payload.get("to", "").strip()
        filename = payload.get("filename", "")
        filesize = payload.get("filesize", 0)
        checksum = payload.get("checksum", "")
        result = self._files.request_transfer(
            username, recipient, filename, filesize, checksum
        )
        return build_message(MsgType.SYS, {"text": result})

    def _handle_file_accept(self, payload: dict) -> None:
        self._files.accept_transfer(payload.get("transfer_id", ""))
        return None

    def _handle_file_reject(self, payload: dict) -> None:
        self._files.reject_transfer(payload.get("transfer_id", ""))
        return None

    def _handle_file_data(self, payload: dict) -> None:
        self._files.handle_file_data(
            payload.get("transfer_id", ""),
            payload.get("chunk_index", 0),
            payload.get("data", ""),
        )
        return None

    def _handle_file_done(self, payload: dict) -> None:
        self._files.handle_file_done(
            payload.get("transfer_id", ""),
            payload.get("checksum", ""),
        )
        return None

    def _handle_file_ack(self, payload: dict) -> None:
        self._files.confirm_transfer(
            payload.get("transfer_id", ""),
            payload.get("status", "") == "completed",
        )
        return None
