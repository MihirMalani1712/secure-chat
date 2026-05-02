# SecureChat -- Secure Multi-Client Chat Application

A TCP/TLS-based chat system supporting chatrooms, private messaging, and encrypted file transfer. Built for the Network Programming course (CSIZC462).

## Features

- **Multi-client**: Concurrent connections via multi-threading
- **Chatrooms**: Create, join, leave rooms with broadcast messaging
- **Private messaging**: Direct messages between users
- **File transfer**: Chunked transfer with SHA-256 integrity verification
- **Security**: TLS 1.2+ encryption, bcrypt password hashing
- **IPC**: Message queues for routing, shared memory for global state

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Generate TLS Certificates

```bash
chmod +x generate_certs.sh
./generate_certs.sh
```

### 3. Start the Server

```bash
python -m server.server
```

### 4. Connect Clients (in separate terminals)

```bash
python -m client.client --host 127.0.0.1 --port 9443
```

## Commands

| Command | Description |
|---|---|
| `/create <room>` | Create a new chatroom |
| `/join <room>` | Join a chatroom |
| `/leave` | Leave current room (return to #general) |
| `/list` | List all rooms |
| `/who` | List users in current room |
| `/online` | List all online users |
| `/msg <user> <text>` | Send a private message |
| `/sendfile <user> <path>` | Send a file to a user |
| `/accept <id>` | Accept a file transfer |
| `/reject <id>` | Reject a file transfer |
| `/help` | Show help |
| `/quit` | Disconnect |

## Project Structure

```
secure-chat/
├── server/
│   ├── server.py          Main server (TLS listener, client threads)
│   ├── auth.py            Authentication (bcrypt, sessions)
│   ├── router.py          Message routing
│   ├── room_manager.py    Chatroom CRUD
│   ├── file_handler.py    File transfer relay
│   ├── ipc.py             Message queue + shared memory
│   ├── config.py          Server configuration
│   └── certs/             TLS certificates
├── client/
│   ├── client.py          Main client (TLS connection, I/O)
│   ├── ui.py              Terminal UI
│   └── file_client.py     File send/receive logic
├── shared/
│   └── protocol.py        Wire protocol (JSON, length-prefixed)
├── tests/                 Unit and integration tests
├── docs/                  HLD, LLD, flow diagrams
├── requirements.txt
├── generate_certs.sh
└── README.md
```

## Architecture

- **Wire protocol**: Length-prefixed (4-byte header) JSON over TLS
- **Concurrency**: One thread per client + dedicated writer thread + file transfer thread pool
- **IPC**: `multiprocessing.shared_memory` for user/room state; `queue.Queue` for internal message routing
- **Security**: TLS 1.2+, bcrypt password hashing, SHA-256 file checksums, per-user rate limiting
