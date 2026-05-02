# SecureChat -- Phase 2 Presentation Slides

**Course**: Network Programming (CSIZC462 / ISZC462 / SSZC462)
**Instructor**: Prof. Vivekananda M R
**Group Number**: ___
**Members**: Member A (ID: ___), Member B (ID: ___)
**Date**: April 2026

> Each section below maps to one slide. Copy the content into your slide deck.

---

## Slide 1: Title Slide

**SecureChat**
A Secure Multi-Client Chat System with Chatrooms, Private Messaging, and File Transfer over TCP/TLS

- Course: Network Programming (CSIZC462 / ISZC462 / SSZC462)
- Instructor: Prof. Vivekananda M R
- Team: Member A (ID), Member B (ID)
- Date: April 2026

---

## Slide 2: Problem Statement

### What problem are we solving?

- Modern networked communication demands **real-time messaging**, **group conversations**, **file exchange**, and **transport-layer security** -- all in one system.
- No lightweight, open-source tool combines **all** of the following while exposing underlying OS and network concepts:
  1. Multi-client concurrent TCP connectivity
  2. Chatroom-based group messaging
  3. Private (direct) one-to-one messaging
  4. Secure file transfer with integrity verification
  5. Transport encryption (TLS 1.2+)
  6. User authentication with hashed credentials
  7. IPC mechanisms (message queues + shared memory)

### Our Solution

**SecureChat** -- a client-server chat application built on TCP sockets wrapped with TLS, using multi-threading and IPC primitives for internal coordination.

---

## Slide 3: Literature Survey

| Solution | Chat | Rooms | Private Msg | File Transfer | Encryption | Auth | IPC Demo |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| IRC (RFC 1459) | Yes | Yes | Yes | Partial (DCC) | No | No | No |
| XMPP (RFC 6120) | Yes | Yes | Yes | Yes (ext.) | Optional | Yes | No |
| Signal Protocol | Yes | Limited | Yes | No | Yes (E2E) | Yes | No |
| Slack / Discord | Yes | Yes | Yes | Yes | Yes (TLS) | Yes | No |
| BitTorrent (BEP 3) | No | No | No | Yes | No | No | No |
| **SecureChat (Ours)** | **Yes** | **Yes** | **Yes** | **Yes** | **Yes (TLS)** | **Yes** | **Yes** |

**Gap identified**: No existing lightweight tool combines all features while demonstrating OS-level socket and IPC concepts suitable for a course project.

---

## Slide 4: Objectives & Achievement

| # | Objective | Success Criterion | Result |
|---|---|---|---|
| O1 | Concurrent multi-client connectivity | 10+ clients simultaneously | **Achieved** -- tested with 10 concurrent TLS sessions |
| O2 | Chatroom-based group messaging | Create/join/leave rooms; broadcast within room | **Achieved** -- full room lifecycle + broadcast |
| O3 | Private (direct) messaging | Messages visible only to sender & recipient | **Achieved** -- targeted delivery via message queue |
| O4 | Secure file transfer | Up to 50 MB; SHA-256 verified | **Achieved** -- chunked relay, integrity confirmed |
| O5 | TLS encryption | Zero plaintext on wire (Wireshark verified) | **Achieved** -- TLS 1.2+, all traffic encrypted |
| O6 | User authentication | bcrypt-hashed passwords; session tokens | **Achieved** -- no plaintext passwords stored |
| O7 | IPC mechanisms | Message queues + shared memory for state | **Achieved** -- Queue per client + POSIX shared memory |

---

## Slide 5: System Architecture (HLD)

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

**Key design decisions**:
- Client-server model over TCP (reliable, ordered delivery)
- TLS wraps every socket -- zero plaintext on the wire
- Thread-per-client concurrency model
- IPC primitives for internal coordination (not just Python objects)

---

## Slide 6: Wire Protocol

### Length-Prefixed JSON over TLS

```
┌──────────────┬─────────────────────────────────┐
│ Header (4B)  │          Payload (JSON)          │
│ uint32 BE    │      UTF-8 encoded bytes         │
│ = len(JSON)  │                                  │
└──────────────┴─────────────────────────────────┘
```

### 14 Message Types

| Type | Direction | Purpose |
|---|---|---|
| AUTH_REGISTER / AUTH_LOGIN | C → S | Registration and login |
| AUTH_RESPONSE | S → C | Success/failure + session token |
| CHAT_MSG | C → S → C | Room broadcast message |
| PRIVATE_MSG | C → S → C | Direct 1:1 message |
| CMD / CMD_RESPONSE | C ↔ S | Commands (/create, /join, /help, etc.) |
| FILE_REQ → FILE_ACCEPT/REJECT → FILE_DATA → FILE_DONE → FILE_ACK | C ↔ S ↔ C | Complete file transfer lifecycle |
| SYS / ERROR | S → C | System notifications and errors |

**Why JSON**: Human-readable, debuggable in Wireshark (before TLS), sufficient for chat-scale payloads.

---

## Slide 7: IPC Mechanisms

### Message Bus (queue.Queue)

- **One queue per connected client** -- decouples message production from delivery
- Router enqueues messages; per-client writer thread dequeues and sends over socket
- Thread-safe: `Queue.put()` and `Queue.get()` are internally locked
- Supports broadcast (enqueue to all room members) and targeted delivery (private messages)

### Shared Memory (multiprocessing.shared_memory)

- **64 KB POSIX shared memory segment** named `securechat_state`
- Stores JSON-serialised global state:
  ```json
  {
    "users": {"alice": {"room": "#general", "addr": "192.168.1.5:45032"}},
    "rooms": {"#general": ["alice"], "#dev": ["bob"]}
  }
  ```
- All handler threads read/write through `threading.Lock`
- `_flush()` serialises state to shared memory buffer after every write

### Why IPC?

Demonstrates OS-level primitives. In a multi-process architecture, shared memory enables cross-process state sharing. Message queues enable asynchronous, decoupled message routing.

---

## Slide 8: Security Implementation

### Transport Layer

- **TLS 1.2+** via Python `ssl` module
- Self-signed X.509 certificate (RSA 4096-bit, generated with OpenSSL)
- All socket communication encrypted -- verified with Wireshark showing only TLS Application Data records

### Authentication

- **bcrypt** password hashing with random salt (cost factor 12)
- Passwords never stored or logged in plaintext
- Session tokens: 64-character random hex strings (`secrets.token_hex(32)`)
- Input validation: alphanumeric usernames (max 32 chars)

### File Integrity

- **SHA-256** checksum computed before sending, verified after reassembly
- Mismatch = transfer rejected + both parties notified

### Rate Limiting

- Sliding window: max 10 messages/second per user
- Exceeding limit returns ERROR and drops the message

---

## Slide 9: Thread Model & Concurrency

```
Server Process
├── Main Thread (accept loop)
├── Client Handler Thread 1
│   ├── Reader (reads from socket → routes via Router)
│   └── Writer (reads from MessageBus queue → writes to socket)
├── Client Handler Thread 2
│   ├── Reader
│   └── Writer
├── ...
└── File Transfer Thread Pool (4 workers)

Client Process
├── Main Thread (stdin reader → sends to server)
└── Receiver Thread (reads from socket → displays messages)
```

- **Thread-per-client**: Simple, matches course content, sufficient for 10-50 clients
- **Separate reader/writer threads**: Non-blocking message delivery; a slow client doesn't block others
- **GIL note**: Python's GIL serialises CPU-bound work, but socket I/O releases the GIL, so network operations effectively parallelise

---

## Slide 10: Demo Highlights

### Feature Walkthrough

1. **Server startup** -- TLS listener on port 9443
2. **Client connects** -- TLS handshake, register/login
3. **Group chat** -- Multiple users in `#general`, messages broadcast to room
4. **Room management** -- `/create #dev`, `/join #dev`, `/leave`, `/list`, `/who`
5. **Private messaging** -- `/msg bob Hey, this is private!`
6. **File transfer** -- `/sendfile bob report.pdf` → accept → chunked relay → SHA-256 verify
7. **Rate limiting** -- Rapid-fire messages trigger throttle
8. **Wireshark capture** -- All traffic is TLS-encrypted (no plaintext visible)

### How to run the demo

```bash
# Machine A (server):
python3 -m server.server

# Machine B (client):
python3 -m client.client --host <server-IP> --port 9443
```

---

## Slide 11: Testing Summary

### Test Suite: 36+ automated tests

| Test Category | File | Tests | What's Covered |
|---|---|---|---|
| Authentication | `test_auth.py` | 11 | Register, login, bcrypt hashing, session tokens, persistence, input validation |
| Room & Router | `test_router.py` | 15 | Room CRUD, join/leave, broadcast, private msg, offline user error, commands |
| File Transfer | `test_file.py` | 7 | Chunking, SHA-256 integrity, corruption detection, multi-chunk reassembly, out-of-order chunks |
| Integration (E2E) | `test_integration.py` | 3 | Real TLS server + 2 clients: register, chat, private msg, room operations |

### Key test results

- bcrypt hashes verified as non-plaintext in `users.json`
- Corrupted file chunks correctly detected and rejected
- Out-of-order chunk reassembly verified
- 10 concurrent clients connected without message loss

---

## Slide 12: Member Contributions

| Area | Member A (Server & IPC) | Member B (Client & Security) |
|---|---|---|
| **Core** | Server socket setup, accept loop, handler threads, graceful shutdown | Client TLS connection, terminal UI, command parsing, receiver thread |
| **IPC** | MessageBus (per-client queues), SharedState (POSIX shared memory) | -- |
| **Features** | Room Manager, Message Router, File Relay | Auth module (bcrypt), File client (chunk/hash), Rate limiting |
| **Testing** | Room + router unit tests, load testing | Auth + file unit tests, integration tests |
| **Docs** | HLD, LLD | Report, PPT, demo recording |
| **Shared** | Wire protocol design, code review, integration testing, viva preparation |

---

## Slide 13: Challenges & Learnings

### Challenges

1. **TCP framing**: TCP is a byte stream -- needed length-prefixed messages to avoid framing bugs
2. **Shared memory serialisation**: JSON encode/decode on every state change; mitigated by keeping state small
3. **Thread safety**: Multiple handler threads accessing shared state -- required careful locking to avoid races
4. **Self-signed certificates**: Clients must disable hostname verification; in production, use a trusted CA

### Key Learnings

1. Low-level socket programming provides deep understanding that high-level frameworks abstract away
2. IPC mechanisms (queues, shared memory) are fundamental to multi-threaded/multi-process server design
3. TLS adds minimal overhead but provides significant security; the `ssl` module makes it straightforward
4. Structured wire protocols (length-prefix + JSON) prevent the most common networking bugs

---

## Slide 14: Future Improvements

| Improvement | Description |
|---|---|
| End-to-end encryption | Client-side key exchange (Diffie-Hellman) so even the server can't read messages |
| GUI client | Web-based UI using WebSocket or desktop app using Tkinter/PyQt |
| Database storage | Replace JSON file with SQLite/PostgreSQL for user credentials and message history |
| Async I/O | Replace thread-per-client with `asyncio` for better scalability (thousands of clients) |
| Message persistence | Offline message delivery and chat history |
| CA-signed certificates | Use Let's Encrypt for production-grade TLS |

---

## Slide 15: Conclusion & Q&A

### Summary

- Built a **complete, working** secure chat system from scratch using TCP sockets, TLS, threads, and IPC
- Demonstrates **7 primary objectives** with measurable outcomes
- **36+ automated tests** covering auth, routing, file integrity, and end-to-end integration
- Directly exercises every major API taught in the Network Programming course

### References

1. RFC 1459 -- Internet Relay Chat Protocol (1993)
2. RFC 6120 -- XMPP Core (2011)
3. RFC 8446 -- TLS 1.3 (2018)
4. Provos & Mazieres -- "A Future-Adaptable Password Scheme" (1999)
5. Stevens, Fenner & Rudoff -- "UNIX Network Programming, Vol. 1" (2003)
6. Python Documentation -- `socket`, `ssl`, `multiprocessing.shared_memory`

**Thank you! Questions?**
