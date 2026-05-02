# Phase 1: Problem Statement Definition and Justification

**Course**: Network Programming (CSIZC462 / ISZC462 / SSZC462)  
**Instructor**: Prof. Vivekananda M R  
**Group Number**: ___  
**Members**: Member A (ID: ___), Member B (ID: ___)  
**Date**: March 2026

---

## 1. Problem Definition

### 1.1 Title

**SecureChat** -- A Secure Multi-Client Chat System with Chatrooms, Private Messaging, and File Transfer over TCP/TLS

### 1.2 Problem Statement

Modern networked communication demands applications that simultaneously provide real-time messaging, organized group conversations, peer-to-peer file exchange, and strong transport-layer security -- all while efficiently managing concurrent connections using operating system primitives.

Despite the availability of commercial tools like Slack, Discord, and Microsoft Teams, there is no lightweight, open-source tool that **combines all of the following** in a single application while exposing the underlying network and OS concepts:

1. Multi-client concurrent connectivity over TCP sockets
2. Chatroom-based group messaging with room management
3. Private (direct) one-to-one messaging
4. Secure file transfer with integrity verification
5. Transport-layer encryption (TLS)
6. User authentication with hashed credential storage
7. Inter-Process Communication (IPC) using message queues and shared memory

This project aims to **design and implement a secure, multi-client chat application** that operates over TCP sockets wrapped with TLS encryption. The server will be built using multi-threading for concurrent client handling and will leverage IPC mechanisms -- specifically **message queues** for internal message routing and **shared memory** for maintaining global state (online users, room memberships) -- demonstrating practical use of operating system capabilities for end-to-end network communication.

### 1.3 Scope

| In Scope | Out of Scope |
|---|---|
| TCP socket-based client-server communication | GUI client (terminal UI only) |
| TLS 1.2+ transport encryption | End-to-end encryption (E2E) |
| Multi-threaded concurrent client handling | Database-backed persistence (uses JSON file) |
| Chatrooms (create, join, leave, broadcast) | Voice/video communication |
| Private messaging between two users | Federation across multiple servers |
| Chunked file transfer with SHA-256 integrity | Peer-to-peer file transfer (uses server relay) |
| User registration and login with bcrypt | OAuth / third-party authentication |
| IPC: message queues + shared memory | Distributed message brokers (e.g., Kafka) |
| Rate limiting and input validation | Full WAF-level security |

### 1.4 System Architecture (High-Level)

```
+-------------+     TLS/TCP      +------------------------------------------+
|  Client 1   |<---------------->|                                          |
+-------------+                  |            SecureChat Server              |
                                 |                                          |
+-------------+     TLS/TCP      |  +------------+    +-----------------+   |
|  Client 2   |<---------------->|  |   Auth     |    |  Room Manager   |   |
+-------------+                  |  |   Module   |    |                 |   |
                                 |  +-----+------+    +--------+--------+   |
+-------------+     TLS/TCP      |        |                    |            |
|  Client N   |<---------------->|  +-----v--------------------v--------+   |
+-------------+                  |  |          Message Router            |   |
                                 |  +-----+-------------------+---------+   |
                                 |        |                   |             |
                                 |  +-----v-------+   +------v----------+  |
                                 |  | Message Bus  |   | File Transfer   |  |
                                 |  | (IPC Queue)  |   |   Handler       |  |
                                 |  +-----+--------+   +-----------------+  |
                                 |        |                                 |
                                 |  +-----v-----------------------------+   |
                                 |  |  Shared Memory (User/Room State)  |   |
                                 |  +-----------------------------------+   |
                                 +------------------------------------------+
```

---

## 2. Literature Survey and Justification

### 2.1 Literature Survey

The following existing solutions were studied to understand the landscape of networked chat and file transfer systems:

#### 2.1.1 IRC -- Internet Relay Chat (RFC 1459, 1993)

- **Protocol**: TCP-based, text commands, channel (room) model
- **Strengths**: Simple, lightweight, battle-tested chatroom design with commands like JOIN, PART, PRIVMSG. Open standard with many client/server implementations.
- **Limitations**: No built-in encryption (IRCv3 added optional TLS but it is not part of the core spec). No native file transfer (DCC is a bolt-on). No standardized authentication mechanism (NickServ is service-level, not protocol-level).
- **Reference**: Oikarinen, J. & Reed, D., "Internet Relay Chat Protocol," RFC 1459, May 1993.

#### 2.1.2 XMPP / Jabber (RFC 6120, 2011)

- **Protocol**: TCP-based, XML stanzas, presence/subscription model
- **Strengths**: Federated (any server can talk to any other), highly extensible via XEPs, supports multi-user chat (XEP-0045), file transfer (XEP-0096/XEP-0234).
- **Limitations**: XML overhead adds parsing complexity and bandwidth cost. File transfer is bolted on via extensions and not seamless. Full implementation is very complex for a course project.
- **Reference**: Saint-Andre, P., "Extensible Messaging and Presence Protocol (XMPP): Core," RFC 6120, March 2011.

#### 2.1.3 Signal Protocol

- **Protocol**: Double Ratchet Algorithm, X3DH key agreement
- **Strengths**: Gold standard for end-to-end encryption with forward secrecy and future secrecy. Used by Signal, WhatsApp, and Facebook Messenger.
- **Limitations**: Primarily designed for 1:1 messaging. Group chat (Sender Keys) is a later addition with different security properties. Key management is complex. Not designed to demonstrate low-level socket/IPC concepts.
- **Reference**: Marlinspike, M. & Perrin, T., "The Double Ratchet Algorithm," Signal Foundation, November 2016.

#### 2.1.4 Slack / Discord

- **Protocol**: WebSocket over HTTPS, REST APIs, proprietary backend
- **Strengths**: Rich UI, channels, threads, file sharing, third-party integrations, enterprise features.
- **Limitations**: Proprietary and cloud-dependent. Does not expose low-level networking, socket programming, or IPC concepts. Cannot be studied or modified at the protocol level.
- **Reference**: Slack Technologies, "Slack API Documentation," https://api.slack.com

#### 2.1.5 BitTorrent (BEP 3)

- **Protocol**: TCP/UDP, chunked transfer, SHA-1 piece hashing, distributed hash table
- **Strengths**: Highly efficient for large file distribution. Integrity verified per-piece via SHA-1 hashes. Scales well with more peers.
- **Limitations**: No messaging capability whatsoever. Purely peer-to-peer with no central coordination for real-time chat. Tracker-based or DHT discovery adds complexity unrelated to chat.
- **Reference**: Cohen, B., "The BitTorrent Protocol Specification," BEP 3, 2008.

### 2.2 Comparative Summary

| Solution | Chat | Rooms | Private Msg | File Transfer | Encryption | Auth | IPC Demo |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| IRC | Yes | Yes | Yes | Partial (DCC) | No | No | No |
| XMPP | Yes | Yes | Yes | Yes (ext.) | Optional | Yes | No |
| Signal | Yes | Limited | Yes | No | Yes (E2E) | Yes | No |
| Slack/Discord | Yes | Yes | Yes | Yes | Yes (TLS) | Yes | No |
| BitTorrent | No | No | No | Yes | No | No | No |
| **SecureChat (Ours)** | **Yes** | **Yes** | **Yes** | **Yes** | **Yes (TLS)** | **Yes** | **Yes** |

### 2.3 Justification

**Why this project is relevant and necessary:**

1. **Fills a gap**: No existing lightweight tool combines chatrooms, private messaging, file transfer, TLS security, and IPC demonstration in a single codebase suitable for learning network programming fundamentals. Existing solutions are either too simplistic (textbook echo servers) or too complex (Slack, XMPP).

2. **Direct alignment with course learning objectives**:
   - **Sockets (TCP)** -- all client-server communication uses raw TCP sockets
   - **SSL/TLS** -- transport-layer security wraps every socket
   - **Multi-threading** -- concurrent client handling via thread-per-client model
   - **Message Queues (IPC)** -- internal message routing between server components
   - **Shared Memory (IPC)** -- fast, lock-coordinated access to global user/room state
   - This project exercises every major API taught in the course.

3. **Practical real-world applicability**: Secure messaging and file transfer underpin enterprise collaboration (Slack, Teams), healthcare communication (HIPAA-compliant chat systems), financial trading platforms (low-latency messaging), and military networks. Understanding how these systems work at the socket level builds directly transferable skills.

4. **Demonstrable and measurable outcomes**: The system produces visible, testable results -- multiple clients chatting in real time, files transferring with progress indicators, encrypted traffic verifiable via Wireshark, and integrity checks that catch corruption.

---

## 3. Objectives

### 3.1 Primary Objectives

| # | Objective | Measurable Success Criterion | Implementation Approach |
|---|---|---|---|
| O1 | **Support concurrent multi-client connectivity** | At least 10 clients connected simultaneously without message loss or degradation | Multi-threaded server with one handler thread per client; dedicated writer thread per client for non-blocking delivery |
| O2 | **Implement chatroom-based group messaging** | Users can create, join, leave rooms; messages broadcast only to members of the sender's current room | Room Manager module backed by shared memory for room state; `MessageBus` for delivery |
| O3 | **Implement private (direct) messaging** | Two users can exchange messages visible only to them; other users in the same room do not see private messages | Server-side user lookup from shared state; targeted enqueue to recipient's message queue |
| O4 | **Implement secure file transfer** | Files up to 50 MB transferred successfully; SHA-256 hash verified on receipt; corrupted transfers detected and rejected | Chunked transfer (8 KB blocks) relayed through the server; base64-encoded chunks in JSON; hash computed before send and verified after reassembly |
| O5 | **Encrypt all communication with TLS** | Zero plaintext data visible in network capture (verifiable with Wireshark/tcpdump) | Python `ssl` module wrapping all sockets with self-signed X.509 certificates; TLS 1.2+ minimum |
| O6 | **Implement user authentication** | Users must register and login before accessing any feature; passwords stored as bcrypt hashes (never plaintext); duplicate login rejected | Auth module with bcrypt hashing (cost factor 12), random 64-char hex session tokens |
| O7 | **Demonstrate IPC mechanisms** | Server uses message queues for internal routing and shared memory for global state management | `queue.Queue` instances per client (message bus); `multiprocessing.shared_memory` for user/room registry with JSON serialization |

### 3.2 Secondary Objectives

| # | Objective | Description |
|---|---|---|
| S1 | **Rate limiting** | Per-user flood protection (max 10 messages/second) to prevent abuse |
| S2 | **Input validation** | Sanitize usernames (alphanumeric, max 32 chars), validate commands, reject malformed messages |
| S3 | **Graceful error handling** | Abrupt client disconnects handled without server crash; resources cleaned up; room members notified |
| S4 | **Comprehensive testing** | Unit tests for auth, routing, file integrity; integration tests with real TLS server and multiple clients |

---

## 4. Timeline and Milestones

### 4.1 Phase-wise Timeline

| Phase | Duration | Key Activities | Deliverables |
|---|---|---|---|
| **Phase 1** | Mar 16 -- Mar 22 | Problem definition, literature survey, objective setting, role assignment | PPT, this document |
| **Phase 2** | Mar 23 -- Apr 18 | Implementation, testing, documentation | Working code, PPT, demo recording, report |
| **Phase 3** | Apr 27 -- Apr 30 | Final presentation, viva voce | Presentation + Q&A |

### 4.2 Detailed Development Milestones (Phase 2 Breakdown)

| Milestone | Duration | Tasks | Dependencies |
|---|---|---|---|
| **M1: TLS Infrastructure** | Mar 23 -- Mar 27 (5 days) | Generate self-signed certs (OpenSSL); implement TLS server listener; implement TLS client connection; verify encrypted handshake | None |
| **M2: Authentication** | Mar 28 -- Mar 31 (4 days) | Implement registration (bcrypt hashing, JSON storage); implement login (hash verification, session tokens); reject duplicate sessions | M1 (needs working TLS connection) |
| **M3: Chatrooms** | Apr 1 -- Apr 5 (5 days) | Implement shared memory state for rooms; create/join/leave room commands; broadcast messaging within rooms; room listing and user listing | M2 (needs authenticated users) |
| **M4: Private Messaging** | Apr 6 -- Apr 8 (3 days) | Implement /msg command; server-side user lookup; targeted delivery via message queue; offline user error handling | M3 (needs user state management) |
| **M5: IPC Integration** | Apr 9 -- Apr 12 (4 days) | Refine message bus (queue per client); integrate shared memory with room manager; implement writer thread per client for async delivery | M3, M4 |
| **M6: File Transfer** | Apr 13 -- Apr 17 (5 days) | Implement file chunking + SHA-256 hashing on client; implement request/accept/reject flow; server relay of chunks; recipient reassembly + integrity verification | M5 (needs working message bus) |
| **M7: Hardening + Testing** | Apr 10 -- Apr 18 (overlapping) | Rate limiting; input validation; unit tests (auth, routing, file integrity); integration tests (multi-client end-to-end); bug fixes | M1--M6 |
| **M8: Documentation** | Apr 13 -- Apr 18 (overlapping) | HLD, LLD, flow diagrams; demo recording; PPT preparation; report writing | M1--M6 |

### 4.3 Gantt Chart

```
Week            Mar 23    Mar 30    Apr 6     Apr 13    Apr 20    Apr 27
                 |          |         |          |         |         |
M1: TLS Setup   [=====]
M2: Auth                [====]
M3: Chatrooms                 [=====]
M4: Private Msg                       [===]
M5: IPC Layer                              [====]
M6: File Xfer                                    [=====]
M7: Testing                                  [=========]
M8: Docs                                        [======]
Phase 2 Submit                                          *
Phase 3 Prep                                         [=======]
Final Present                                                   *
```

---

## 5. Requirements for Problem Solving

### 5.1 Hardware Requirements

| Requirement | Specification |
|---|---|
| Machines | Minimum 2 (can be physical, VMs, or containers on the same network) |
| Operating System | Linux (Ubuntu 20.04+ recommended); macOS also supported |
| RAM | Minimum 4 GB per machine |
| Network | LAN connectivity between server and client machines |
| Storage | ~100 MB for code, dependencies, and test files |

### 5.2 Software Requirements

| Category | Tool / Library | Purpose |
|---|---|---|
| Language | Python 3.10+ | Primary implementation language |
| TLS Certificates | OpenSSL CLI | Generate self-signed X.509 certificates |
| Core Libraries | `socket`, `ssl`, `threading` | TCP sockets, TLS wrapping, multi-threading |
| IPC Libraries | `multiprocessing.shared_memory`, `queue.Queue` | Shared memory for state, message queues for routing |
| Security | `bcrypt` (pip package) | Password hashing with salt |
| Hashing | `hashlib` (stdlib) | SHA-256 for file integrity |
| Encoding | `json`, `struct`, `base64` (stdlib) | Wire protocol, framing, file chunk encoding |
| Testing | `pytest` (pip package) | Unit and integration testing |
| Verification | Wireshark / tcpdump (optional) | Verify TLS encryption on the wire |
| Performance | `matplotlib` (optional) | Generate charts for the report |

### 5.3 Knowledge Prerequisites

| Concept | Source |
|---|---|
| TCP/IP socket programming | Course lectures (Weeks 1--4) |
| POSIX threads and synchronization (mutexes, locks) | Course lectures (Weeks 5--6) |
| IPC mechanisms: message queues, shared memory, pipes | Course lectures (Weeks 7--8) |
| TLS/SSL fundamentals (handshake, certificates) | Course lectures + OpenSSL documentation |
| Password hashing (bcrypt, salting) | Self-study / security references |
| JSON serialization, binary framing | Python standard library documentation |

---

## 6. Roles and Responsibilities

### 6.1 Member A -- Server Architecture and IPC

| Area | Specific Responsibilities |
|---|---|
| **Server Core** | TLS listener socket setup; accepting connections; spawning handler threads; connection lifecycle management; graceful shutdown on SIGINT/SIGTERM |
| **IPC Layer** | Design and implement `MessageBus` (per-client queues for async delivery); design and implement `SharedState` (POSIX shared memory for user/room registry); thread-safe locking |
| **Chatroom Manager** | Room creation/deletion; join/leave logic; membership tracking; broadcast message delivery to room members |
| **Message Router** | Central dispatch: route incoming messages to room manager, private message handler, file handler, or command processor based on message type |
| **File Relay** | Server-side file transfer relay: store pending transfers, forward chunks from sender to recipient, signal completion |
| **Testing** | Write server unit tests (room operations, routing logic); load testing with 10+ scripted concurrent clients |

### 6.2 Member B -- Client, Security, and Documentation

| Area | Specific Responsibilities |
|---|---|
| **Client Application** | TLS client connection setup; terminal UI with ANSI-colored output; command parsing (`/create`, `/join`, `/msg`, `/sendfile`, etc.); receiver thread for incoming messages |
| **Authentication** | Registration flow (bcrypt hashing, JSON persistence); login flow (hash verification, session token); input validation (alphanumeric usernames, length limits) |
| **File Transfer Client** | Client-side file reading/chunking; SHA-256 hash computation; base64 encoding of chunks; file receive/reassembly; integrity verification; save to disk |
| **Security Hardening** | Rate limiting (sliding window, 10 msg/sec); input sanitization; flood protection; duplicate session rejection |
| **Documentation** | Report writing (Abstract, Problem Definition, Literature Survey, HLD, LLD, Flow Diagrams, Source Code, Results, References); PPT preparation; demo screen recording |
| **Testing** | Write auth unit tests (register, login, hashing, persistence); file transfer tests (chunking, integrity, corruption detection); end-to-end integration tests |

### 6.3 Shared Responsibilities

| Activity | Both Members |
|---|---|
| **Wire Protocol Design** | Agree on message format (length-prefixed JSON), message types, and payload schemas |
| **Code Review** | Each member reviews the other's code before integration |
| **Integration Testing** | Joint testing of server + client interaction |
| **Final Presentation** | Both present during Phase 3; both must answer viva questions on any part of the project |
| **Viva Preparation** | Study all components (not just assigned ones) to ensure comprehensive understanding |

---

## 7. Expected Outcomes

Upon completion, the project will demonstrate:

1. A working multi-client chat server supporting 10+ concurrent TLS connections
2. Chatroom management with create, join, leave, and broadcast functionality
3. Private messaging between any two online users
4. Secure file transfer (up to 50 MB) with SHA-256 integrity verification
5. Zero plaintext on the wire (TLS 1.2+), verifiable with packet capture tools
6. Passwords stored exclusively as bcrypt hashes
7. IPC mechanisms (message queues and shared memory) used for internal server coordination
8. Comprehensive test suite (36+ automated tests) covering auth, routing, file transfer, and integration
9. Complete documentation: HLD, LLD, flow diagrams, and project report

---

## References

1. Oikarinen, J. & Reed, D., "Internet Relay Chat Protocol," RFC 1459, IETF, May 1993.
2. Saint-Andre, P., "Extensible Messaging and Presence Protocol (XMPP): Core," RFC 6120, IETF, March 2011.
3. Marlinspike, M. & Perrin, T., "The Double Ratchet Algorithm," Signal Foundation, November 2016.
4. Cohen, B., "The BitTorrent Protocol Specification," BEP 3, 2008.
5. Rescorla, E., "The Transport Layer Security (TLS) Protocol Version 1.3," RFC 8446, IETF, August 2018.
6. Provos, N. & Mazieres, D., "A Future-Adaptable Password Scheme," USENIX Annual Technical Conference, 1999.
7. Stevens, W. R., Fenner, B. & Rudoff, A. M., "UNIX Network Programming, Volume 1: The Sockets Networking API," 3rd Edition, Addison-Wesley, 2003.
8. Python Software Foundation, "socket -- Low-level networking interface," Python 3.12 Documentation.
9. Python Software Foundation, "ssl -- TLS/SSL wrapper for socket objects," Python 3.12 Documentation.
10. Python Software Foundation, "multiprocessing.shared_memory," Python 3.12 Documentation.
