# High-Level Design (HLD) -- SecureChat

## 1. System Overview

SecureChat is a secure, multi-client chat application that provides chatrooms, private messaging, and file transfer over TLS-encrypted TCP sockets. The system follows a client-server architecture where a central server manages all communication.

## 2. Architecture Diagram

```
┌─────────────┐     TLS/TCP      ┌──────────────────────────────────────────┐
│  Client 1   │◄────────────────►│                                          │
└─────────────┘                  │              SecureChat Server            │
                                 │                                          │
┌─────────────┐     TLS/TCP      │  ┌────────────┐    ┌─────────────────┐  │
│  Client 2   │◄────────────────►│  │   Auth      │    │  Room Manager   │  │
└─────────────┘                  │  │   Module     │    │                 │  │
                                 │  └──────┬───────┘    └────────┬────────┘  │
┌─────────────┐     TLS/TCP      │         │                     │          │
│  Client N   │◄────────────────►│  ┌──────▼─────────────────────▼────────┐ │
└─────────────┘                  │  │          Message Router              │ │
                                 │  └──────┬───────────────────┬──────────┘ │
                                 │         │                   │            │
                                 │  ┌──────▼───────┐   ┌──────▼──────────┐ │
                                 │  │ Message Bus   │   │ File Transfer   │ │
                                 │  │ (IPC Queue)   │   │   Handler       │ │
                                 │  └──────┬───────┘   └─────────────────┘ │
                                 │         │                                │
                                 │  ┌──────▼───────────────────────────┐   │
                                 │  │  Shared Memory (User/Room State) │   │
                                 │  └──────────────────────────────────┘   │
                                 └──────────────────────────────────────────┘
```

## 3. Component Description

### 3.1 Server Components

| Component | Responsibility |
|---|---|
| **TLS Listener** | Accepts incoming TLS connections, spawns handler threads |
| **Auth Module** | User registration/login, bcrypt password hashing, session management |
| **Message Router** | Dispatches messages to the correct handler based on type |
| **Room Manager** | CRUD operations on chatrooms, membership tracking, broadcast |
| **File Transfer Handler** | Manages file transfer lifecycle (request, accept, relay, verify) |
| **Message Bus (IPC)** | Thread-safe queue for routing messages between handler threads |
| **Shared Memory** | POSIX shared memory segment storing online users and room state |

### 3.2 Client Components

| Component | Responsibility |
|---|---|
| **TLS Client** | Establishes encrypted connection to the server |
| **Terminal UI** | Parses user commands, formats and displays messages |
| **File Client** | Reads/chunks files for sending, reassembles and verifies received files |

## 4. Technology Stack

| Layer | Technology |
|---|---|
| Language | Python 3.10+ |
| Transport | TCP sockets (`socket` module) |
| Security | TLS 1.2+ (`ssl` module), bcrypt, SHA-256 |
| Concurrency | `threading` (one thread per client + writer thread) |
| IPC | `queue.Queue` (message bus), `multiprocessing.shared_memory` |
| Persistence | JSON file for user credentials |

## 5. Communication Flow

1. Client connects to server via TLS handshake
2. Client authenticates (register or login)
3. Server places user in `#general` room, notifies room members
4. Client sends messages; server routes to room or individual
5. File transfers: request -> accept/reject -> chunked relay -> integrity verify
6. On disconnect, server cleans up user state and notifies room

## 6. Security Architecture

- **Transport**: All data encrypted with TLS 1.2+ (self-signed certificates)
- **Authentication**: bcrypt-hashed passwords, session tokens
- **File Integrity**: SHA-256 checksums verified after transfer
- **Rate Limiting**: Per-user message throttling (10 msg/sec)
- **Input Validation**: Username must be alphanumeric (max 32 chars), sanitized commands

## 7. Non-Functional Requirements

| Requirement | Target |
|---|---|
| Concurrent clients | 10+ simultaneous |
| Message latency | < 500ms on LAN |
| File transfer size | Up to 50 MB |
| Encryption | TLS 1.2+ (zero plaintext on wire) |
| Availability | Graceful shutdown on SIGINT/SIGTERM |
