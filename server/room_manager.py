"""
Chatroom manager -- create, join, leave, list rooms, broadcast to rooms.

Delegates state storage to SharedState (shared memory backed) and message
delivery to the MessageBus (IPC message queue).
"""

from shared.protocol import MsgType, build_message
from server.ipc import SharedState, MessageBus


class RoomManager:
    def __init__(self, state: SharedState, bus: MessageBus):
        self._state = state
        self._bus = bus

    def create_room(self, room: str, creator: str) -> str:
        if not room.startswith("#"):
            room = "#" + room
        if self._state.create_room(room):
            return f"Room {room} created."
        return f"Room {room} already exists."

    def join_room(self, username: str, room: str) -> str:
        if not room.startswith("#"):
            room = "#" + room
        if self._state.join_room(username, room):
            self._notify_room(room, f"{username} has joined {room}.", username)
            return f"Joined {room}."
        return f"Room {room} does not exist. Use /create {room} first."

    def leave_room(self, username: str) -> str:
        old = self._state.leave_room(username)
        if old is None:
            return "You are already in #general."
        self._notify_room(old, f"{username} has left {old}.", username)
        return f"Left {old}. You are now in #general."

    def list_rooms(self) -> str:
        rooms = self._state.list_rooms()
        if not rooms:
            return "No rooms available."
        lines = [f"  {r}  ({n} online)" for r, n in rooms.items()]
        return "Rooms:\n" + "\n".join(lines)

    def who(self, username: str) -> str:
        room = self._state.get_user_room(username)
        if room is None:
            return "You are not in any room."
        members = self._state.get_room_members(room)
        return f"Users in {room}: {', '.join(members)}"

    def broadcast_to_room(self, sender: str, text: str) -> None:
        room = self._state.get_user_room(sender)
        if room is None:
            return
        members = self._state.get_room_members(room)
        msg = build_message(
            MsgType.CHAT_MSG,
            {"text": text, "room": room},
            sender=sender,
        )
        self._bus.broadcast(members, msg, exclude=sender)

    def _notify_room(self, room: str, text: str,
                     exclude: str | None = None) -> None:
        members = self._state.get_room_members(room)
        msg = build_message(MsgType.SYS, {"text": text})
        self._bus.broadcast(members, msg, exclude=exclude)
