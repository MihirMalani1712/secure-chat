"""Unit tests for the message router and room manager."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "deps"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.protocol import MsgType, build_message
from server.ipc import SharedState, MessageBus
from server.room_manager import RoomManager
from server.file_handler import FileTransferManager
from server.router import Router


class TestRoomManager:
    def setup_method(self):
        self.state = SharedState()
        self.bus = MessageBus()
        self.rooms = RoomManager(self.state, self.bus)

    def teardown_method(self):
        self.state.cleanup()

    def test_create_room(self):
        result = self.rooms.create_room("test", "alice")
        assert "created" in result.lower()

    def test_create_duplicate_room(self):
        self.rooms.create_room("test", "alice")
        result = self.rooms.create_room("test", "alice")
        assert "already exists" in result.lower()

    def test_join_room(self):
        self.state.add_user("alice", "127.0.0.1:1234")
        self.bus.register("alice")
        self.rooms.create_room("dev", "alice")
        result = self.rooms.join_room("alice", "dev")
        assert "joined" in result.lower()
        assert self.state.get_user_room("alice") == "#dev"

    def test_join_nonexistent_room(self):
        self.state.add_user("alice", "127.0.0.1:1234")
        result = self.rooms.join_room("alice", "nope")
        assert "does not exist" in result.lower()

    def test_leave_room(self):
        self.state.add_user("alice", "127.0.0.1:1234")
        self.bus.register("alice")
        self.rooms.create_room("dev", "alice")
        self.rooms.join_room("alice", "dev")
        result = self.rooms.leave_room("alice")
        assert "left" in result.lower()
        assert self.state.get_user_room("alice") == "#general"

    def test_leave_general_noop(self):
        self.state.add_user("alice", "127.0.0.1:1234")
        result = self.rooms.leave_room("alice")
        assert "already" in result.lower()

    def test_list_rooms(self):
        result = self.rooms.list_rooms()
        assert "#general" in result

    def test_who(self):
        self.state.add_user("alice", "127.0.0.1:1234")
        result = self.rooms.who("alice")
        assert "alice" in result

    def test_broadcast_to_room(self):
        self.state.add_user("alice", "1")
        self.state.add_user("bob", "2")
        self.bus.register("alice")
        q_bob = self.bus.register("bob")
        self.rooms.broadcast_to_room("alice", "hello!")
        msg = q_bob.get(timeout=1)
        assert msg["payload"]["text"] == "hello!"
        assert msg["from"] == "alice"


class TestRouter:
    def setup_method(self):
        self.state = SharedState()
        self.bus = MessageBus()
        self.rooms = RoomManager(self.state, self.bus)
        self.files = FileTransferManager(self.bus)
        self.router = Router(self.state, self.bus, self.rooms, self.files)

    def teardown_method(self):
        self.state.cleanup()
        self.files.shutdown()

    def test_chat_message_broadcast(self):
        self.state.add_user("alice", "1")
        self.state.add_user("bob", "2")
        self.bus.register("alice")
        q_bob = self.bus.register("bob")

        msg = build_message(MsgType.CHAT_MSG, {"text": "hi everyone"})
        self.router.route("alice", msg)
        received = q_bob.get(timeout=1)
        assert received["payload"]["text"] == "hi everyone"

    def test_private_message(self):
        self.state.add_user("alice", "1")
        self.state.add_user("bob", "2")
        self.bus.register("alice")
        q_bob = self.bus.register("bob")

        msg = build_message(MsgType.PRIVATE_MSG, {"to": "bob", "text": "secret"})
        resp = self.router.route("alice", msg)
        assert resp is not None  # confirmation to sender

        received = q_bob.get(timeout=1)
        assert received["type"] == MsgType.PRIVATE_MSG
        assert received["payload"]["text"] == "secret"

    def test_private_message_offline_user(self):
        self.state.add_user("alice", "1")
        msg = build_message(MsgType.PRIVATE_MSG, {"to": "ghost", "text": "hello?"})
        resp = self.router.route("alice", msg)
        assert resp["type"] == MsgType.ERROR

    def test_help_command(self):
        msg = build_message(MsgType.CMD, {"cmd": "help", "args": ""})
        resp = self.router.route("alice", msg)
        assert "Commands" in resp["payload"]["text"]

    def test_online_command(self):
        self.state.add_user("alice", "1")
        self.state.add_user("bob", "2")
        msg = build_message(MsgType.CMD, {"cmd": "online", "args": ""})
        resp = self.router.route("alice", msg)
        assert "alice" in resp["payload"]["text"]
        assert "bob" in resp["payload"]["text"]

    def test_unknown_command(self):
        msg = build_message(MsgType.CMD, {"cmd": "foobar", "args": ""})
        resp = self.router.route("alice", msg)
        assert "unknown" in resp["payload"]["text"].lower()
