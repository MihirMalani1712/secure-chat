# Low-Level Design (LLD) -- SecureChat

## 1. Wire Protocol

All communication uses length-prefixed JSON over TLS.

### Message Frame
```
┌──────────────┬─────────────────────────────────┐
│ Header (4B)  │          Payload (JSON)          │
│ uint32 BE    │      UTF-8 encoded bytes         │
│ = len(JSON)  │                                  │
└──────────────┴─────────────────────────────────┘
```

### Message Schema
```json
{
  "type": "CHAT_MSG | PRIVATE_MSG | CMD | AUTH_LOGIN | FILE_REQ | ...",
  "from": "sender_username",
  "to": "recipient_username_or_room",
  "payload": { ... },
  "timestamp": "2026-03-19T10:30:00+00:00"
}
```

### Message Types

| Type | Direction | Payload Fields |
|---|---|---|
| `AUTH_REGISTER` | C -> S | `username`, `password` |
| `AUTH_LOGIN` | C -> S | `username`, `password` |
| `AUTH_RESPONSE` | S -> C | `success`, `text`, `token` |
| `CHAT_MSG` | C -> S -> C | `text`, `room` |
| `PRIVATE_MSG` | C -> S -> C | `to`, `text` |
| `CMD` | C -> S | `cmd`, `args` |
| `CMD_RESPONSE` | S -> C | `text` |
| `FILE_REQ` | C -> S -> C | `to`, `filename`, `filesize`, `checksum` |
| `FILE_ACCEPT` | C -> S -> C | `transfer_id` |
| `FILE_REJECT` | C -> S -> C | `transfer_id` |
| `FILE_DATA` | C -> S -> C | `transfer_id`, `chunk_index`, `data` (base64) |
| `FILE_DONE` | C -> S -> C | `transfer_id`, `checksum` |
| `FILE_ACK` | S -> C | `transfer_id`, `status` |
| `SYS` | S -> C | `text` |
| `ERROR` | S -> C | `text` |

## 2. Module Design

### 2.1 shared/protocol.py
- `MsgType` enum: All message type constants
- `build_message()`: Constructs a message dict with timestamp
- `send_message(sock, msg)`: Serialises to JSON, prepends 4-byte length, sends
- `recv_message(sock)`: Reads 4-byte header, reads payload, deserialises JSON
- `_recv_exact(sock, n)`: Reads exactly `n` bytes (handles partial reads)

### 2.2 server/ipc.py

**MessageBus**:
- `_queues: dict[str, Queue]` -- one Queue per connected user
- `register(client_id)` -> Queue: Creates and returns a queue for a new client
- `unregister(client_id)`: Removes the queue
- `enqueue(client_id, msg)`: Puts a message on a user's queue
- `broadcast(client_ids, msg, exclude)`: Enqueues to all listed users
- `dequeue(client_id, timeout)`: Non-blocking read from a user's queue

**SharedState**:
- Uses `multiprocessing.shared_memory.SharedMemory` (64 KB segment)
- Internal `_state` dict: `{"users": {name: {room, addr}}, "rooms": {name: [members]}}`
- Thread-safe via `threading.Lock`
- `_flush()`: Serialises `_state` to the shared memory buffer as JSON
- Public API: `add_user`, `remove_user`, `get_user_room`, `get_room_members`, `create_room`, `join_room`, `leave_room`, `list_rooms`, `list_online_users`, `is_online`

### 2.3 server/auth.py

**AuthManager**:
- `_users: dict[str, str]` -- username -> bcrypt hash (persisted to JSON file)
- `_sessions: dict[str, str]` -- token -> username (in-memory)
- `register(username, password)`: Validates input, hashes with bcrypt, saves
- `login(username, password)`: Verifies bcrypt hash, issues random 64-hex-char token
- `validate_session(token)`: Returns username or None
- `logout(token)`: Removes session

### 2.4 server/room_manager.py

**RoomManager**:
- Delegates state to `SharedState`
- `create_room(room, creator)`: Prepends '#' if missing, calls `state.create_room`
- `join_room(username, room)`: Moves user, notifies room members
- `leave_room(username)`: Moves user back to #general
- `broadcast_to_room(sender, text)`: Gets room members, builds CHAT_MSG, broadcasts via MessageBus

### 2.5 server/router.py

**Router**:
- `route(username, message) -> dict | None`: Main dispatch method
- Routes by `msg.type` to: `_handle_chat`, `_handle_private`, `_handle_command`, `_handle_file_*`
- Returns direct response (to sender) or None (broadcast handled by bus)

### 2.6 server/file_handler.py

**FileTransferManager**:
- `_pending: dict[str, dict]` -- transfer_id -> metadata
- `request_transfer()`: Stores metadata, notifies recipient via bus
- `accept_transfer()`: Notifies sender to begin streaming
- `handle_file_data()`: Relays chunk from sender to recipient via bus
- `handle_file_done()`: Signals recipient to verify
- `confirm_transfer()`: Cleans up, notifies both parties

### 2.7 server/server.py

**SecureChatServer**:
- `start()`: Creates TLS context, binds, listens, accepts in loop
- `_handle_client(sock, addr)`: Per-client lifecycle thread
  - Calls `_authenticate()` (up to 3 attempts)
  - Registers user in SharedState and MessageBus
  - Spawns writer thread, runs reader loop
  - On exit: cleans up state, notifies room
- `_reader_loop()`: Reads messages from socket, checks rate limit, routes
- `_writer_loop()`: Dequeues from MessageBus, sends to socket
- `_check_rate_limit()`: Sliding window (timestamps list per user)

### 2.8 client/client.py

**SecureChatClient**:
- `connect()`: Creates TLS context (CERT_NONE for self-signed), connects
- `authenticate()`: Prompts user, sends AUTH message, checks response
- `run()`: Starts recv_loop thread, reads stdin in main thread
- `_recv_loop()`: Reads messages, intercepts file transfer messages, displays others
- File send: `prepare_file()` -> FILE_REQ -> wait for ACCEPT -> stream chunks -> FILE_DONE
- File receive: accumulate FILE_DATA chunks -> FILE_DONE triggers verify + save

## 3. Thread Model

```
Server Process
├── Main Thread (accept loop)
├── Client Handler Thread 1
│   ├── Reader (reads from socket)
│   └── Writer (reads from MessageBus queue, writes to socket)
├── Client Handler Thread 2
│   ├── Reader
│   └── Writer
├── ...
└── File Transfer Thread Pool (4 workers)

Client Process
├── Main Thread (stdin reader, sends to server)
└── Receiver Thread (reads from socket, displays messages)
```

## 4. Sequence Diagrams

### 4.1 Authentication Flow
```
Client                          Server
  │                                │
  │─── AUTH_LOGIN {user, pass} ───►│
  │                                │── verify bcrypt hash
  │                                │── generate session token
  │◄── AUTH_RESPONSE {ok, token} ──│
  │                                │── add user to SharedState
  │◄── SYS {Welcome message} ─────│
  │                                │── notify room members
```

### 4.2 Chat Message Flow
```
Alice                    Server                    Bob
  │                        │                        │
  │── CHAT_MSG {text} ────►│                        │
  │                        │── get alice's room      │
  │                        │── get room members      │
  │                        │── enqueue to bob's queue │
  │                        │────── CHAT_MSG ────────►│
```

### 4.3 File Transfer Flow
```
Sender                   Server                  Receiver
  │                        │                        │
  │── FILE_REQ ───────────►│                        │
  │                        │── store pending         │
  │                        │── FILE_REQ ───────────►│
  │                        │                        │
  │                        │◄── FILE_ACCEPT ────────│
  │◄── FILE_ACCEPT ────────│                        │
  │                        │                        │
  │── FILE_DATA[0] ───────►│── FILE_DATA[0] ──────►│
  │── FILE_DATA[1] ───────►│── FILE_DATA[1] ──────►│
  │── ...                  │── ...                  │
  │── FILE_DONE {sha256} ─►│── FILE_DONE ─────────►│
  │                        │                        │── verify SHA-256
  │                        │◄── FILE_ACK ───────────│
  │◄── FILE_ACK ───────────│                        │
```

## 5. Data Structures

### Shared Memory Layout
```
Bytes 0-3:   uint32 BE = length of JSON data
Bytes 4-N:   UTF-8 JSON:
{
  "users": {
    "alice": {"room": "#general", "addr": "192.168.1.5:45032"},
    "bob":   {"room": "#dev",     "addr": "192.168.1.8:51200"}
  },
  "rooms": {
    "#general": ["alice"],
    "#dev":     ["bob"]
  }
}
```

### User Credentials (users.json)
```json
{
  "alice": "$2b$12$LJ3m5...hashed...",
  "bob":   "$2b$12$Kx9p2...hashed..."
}
```

## 6. Error Handling

| Scenario | Handling |
|---|---|
| Client disconnects abruptly | Reader loop catches OSError, cleans up state |
| Auth fails 3 times | Server closes connection |
| Private msg to offline user | ERROR response to sender |
| File too large | ERROR response (exceeds 50 MB limit) |
| File integrity check fails | FILE_ACK with "failed" status to both parties |
| Rate limit exceeded | ERROR response, message dropped |
| Invalid command | CMD_RESPONSE with "Unknown command" |
