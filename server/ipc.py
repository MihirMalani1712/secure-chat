"""
IPC layer using POSIX-style message queues and shared memory.

- MessageBus: Thread-safe message queue for routing chat/file messages
  between handler threads.
- SharedState: Shared-memory backed registry of online users and room
  memberships, accessible from all handler threads without passing Python
  objects through the GIL bottleneck.
"""

import json
import threading
from collections import defaultdict
from multiprocessing import shared_memory
from queue import Queue, Empty

_SHM_NAME = "securechat_state"
_SHM_SIZE = 1024 * 64  # 64 KB for state


class MessageBus:
    """Internal message queue for routing messages between components."""

    def __init__(self):
        self._queues: dict[str, Queue] = {}
        self._lock = threading.Lock()

    def register(self, client_id: str) -> Queue:
        with self._lock:
            q: Queue = Queue()
            self._queues[client_id] = q
            return q

    def unregister(self, client_id: str) -> None:
        with self._lock:
            self._queues.pop(client_id, None)

    def enqueue(self, client_id: str, message: dict) -> bool:
        with self._lock:
            q = self._queues.get(client_id)
        if q is None:
            return False
        q.put(message)
        return True

    def broadcast(self, client_ids: list[str], message: dict,
                  exclude: str | None = None) -> None:
        for cid in client_ids:
            if cid != exclude:
                self.enqueue(cid, message)

    def dequeue(self, client_id: str, timeout: float = 0.1) -> dict | None:
        with self._lock:
            q = self._queues.get(client_id)
        if q is None:
            return None
        try:
            return q.get(timeout=timeout)
        except Empty:
            return None


class SharedState:
    """
    Shared-memory backed global state for online users and room memberships.

    Uses a shared memory segment to store serialised JSON state.  A threading
    lock coordinates writes so that all handler threads see a consistent view.
    """

    def __init__(self):
        self._lock = threading.Lock()
        try:
            self._shm = shared_memory.SharedMemory(
                name=_SHM_NAME, create=True, size=_SHM_SIZE
            )
            self._owner = True
        except FileExistsError:
            self._shm = shared_memory.SharedMemory(
                name=_SHM_NAME, create=False
            )
            self._owner = False
        self._state: dict = {
            "users": {},       # username -> {"room": str, "addr": str}
            "rooms": {         # room_name -> [username, ...]
                "#general": []
            },
        }
        self._flush()

    # -- public api --

    def add_user(self, username: str, addr: str) -> None:
        with self._lock:
            self._state["users"][username] = {
                "room": "#general",
                "addr": addr,
            }
            self._state["rooms"].setdefault("#general", [])
            if username not in self._state["rooms"]["#general"]:
                self._state["rooms"]["#general"].append(username)
            self._flush()

    def remove_user(self, username: str) -> None:
        with self._lock:
            info = self._state["users"].pop(username, None)
            if info:
                room = info.get("room", "#general")
                members = self._state["rooms"].get(room, [])
                if username in members:
                    members.remove(username)
            self._flush()

    def get_user_room(self, username: str) -> str | None:
        with self._lock:
            info = self._state["users"].get(username)
            return info["room"] if info else None

    def get_room_members(self, room: str) -> list[str]:
        with self._lock:
            return list(self._state["rooms"].get(room, []))

    def list_rooms(self) -> dict[str, int]:
        with self._lock:
            return {r: len(m) for r, m in self._state["rooms"].items()}

    def list_online_users(self) -> list[str]:
        with self._lock:
            return list(self._state["users"].keys())

    def is_online(self, username: str) -> bool:
        with self._lock:
            return username in self._state["users"]

    def create_room(self, room: str) -> bool:
        with self._lock:
            if room in self._state["rooms"]:
                return False
            self._state["rooms"][room] = []
            self._flush()
            return True

    def join_room(self, username: str, room: str) -> bool:
        with self._lock:
            if room not in self._state["rooms"]:
                return False
            info = self._state["users"].get(username)
            if not info:
                return False
            old_room = info["room"]
            if old_room == room:
                return True
            members_old = self._state["rooms"].get(old_room, [])
            if username in members_old:
                members_old.remove(username)
            info["room"] = room
            if username not in self._state["rooms"][room]:
                self._state["rooms"][room].append(username)
            self._flush()
            return True

    def leave_room(self, username: str) -> str | None:
        """Move user back to #general. Returns the room they left."""
        with self._lock:
            info = self._state["users"].get(username)
            if not info:
                return None
            old_room = info["room"]
            if old_room == "#general":
                return None
            members = self._state["rooms"].get(old_room, [])
            if username in members:
                members.remove(username)
            info["room"] = "#general"
            if username not in self._state["rooms"]["#general"]:
                self._state["rooms"]["#general"].append(username)
            self._flush()
            return old_room

    # -- internal --

    def _flush(self) -> None:
        """Serialise state into shared memory segment."""
        data = json.dumps(self._state).encode("utf-8")
        buf = self._shm.buf
        buf[:4] = len(data).to_bytes(4, "big")
        buf[4: 4 + len(data)] = data

    def cleanup(self) -> None:
        self._shm.close()
        if self._owner:
            try:
                self._shm.unlink()
            except FileNotFoundError:
                pass
