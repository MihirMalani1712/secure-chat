# Phase 3 -- Final Presentation & Viva Notes

## Presentation Outline (12 minutes)

### Slide 1: Title (30 sec)
- SecureChat: Secure Multi-Client Chat with File Transfer
- Team members, course name, date

### Slide 2: Refined Problem Statement (1 min)
- What we built and why
- Scope: chatrooms, private messaging, file transfer, TLS security, IPC

### Slide 3-4: Literature Survey (1.5 min)
- IRC, XMPP, Signal, Slack, BitTorrent comparison table
- Gap: no lightweight tool combining all features while demonstrating OS primitives

### Slide 5: Objectives & Achievement (1.5 min)
- Table of 7 objectives with measurable criteria and results
- Highlight: 10 concurrent clients tested, TLS verified via Wireshark, SHA-256 integrity confirmed

### Slide 6: Architecture (HLD) (1.5 min)
- Architecture diagram
- Walk through: client -> TLS -> server -> router -> room/file handler -> IPC -> delivery

### Slide 7: Wire Protocol & Key Design (1 min)
- Length-prefixed JSON, message types table
- Why JSON: human-readable, easy to debug, good enough for this scale

### Slide 8: IPC Mechanisms (1.5 min)
- Message Queue: how the bus routes messages between handler threads
- Shared Memory: how room/user state is stored and accessed
- Diagram showing data flow through IPC

### Slide 9: Security Implementation (1 min)
- TLS handshake, bcrypt storage, SHA-256 file verification
- Screenshot of Wireshark showing encrypted traffic

### Slide 10: Demo Highlights (1.5 min)
- Screenshots or short video clips:
  - Multiple clients chatting
  - Room creation and switching
  - Private messaging
  - File transfer with progress
  - Rate limiting in action

### Slide 11: Member Contributions (1 min)
- Table: Member A (server, IPC, rooms, router) / Member B (client, auth, files, docs)
- Shared: protocol design, testing, presentation

### Slide 12: Conclusion & Q&A (1 min)
- Key learnings
- Potential improvements (E2E encryption, GUI client, database storage)

---

## Viva Q&A Preparation

### Both members must be able to answer ALL of these:

#### Sockets & TCP
- Q: Why TCP and not UDP for chat?
- A: Chat requires reliable, ordered delivery. TCP guarantees this. UDP would need application-level reliability (ACKs, retransmission), adding complexity without benefit for this use case.

- Q: What is the purpose of `SO_REUSEADDR`?
- A: Allows the server to bind to the same port immediately after restart, even if the OS hasn't fully released the previous socket (TIME_WAIT state).

- Q: How do you handle partial reads on TCP?
- A: `_recv_exact()` loops until exactly N bytes are read. TCP is a stream protocol, so a single `recv()` may return fewer bytes than requested.

#### TLS / Security
- Q: What TLS version do you use and why?
- A: TLS 1.2+ (minimum). TLS 1.0/1.1 are deprecated due to known vulnerabilities (POODLE, BEAST).

- Q: Why self-signed certificates? What would change in production?
- A: For development/testing. In production, we'd use certificates from a trusted CA (e.g., Let's Encrypt) so clients can verify server identity.

- Q: How are passwords stored?
- A: bcrypt hash with random salt. bcrypt is intentionally slow (cost factor), making brute-force attacks impractical. Passwords are never stored or logged in plaintext.

#### IPC
- Q: Why use shared memory for user/room state?
- A: Fast read access from any thread without serialisation overhead. In a multi-process architecture, shared memory allows processes to share state without message passing. Here we demonstrate the concept with threads.

- Q: How does the message queue work internally?
- A: Each connected user has a dedicated `Queue` object. When a message targets a user, the router enqueues it. The user's writer thread dequeues and sends over the socket. This decouples message production from delivery.

- Q: What happens if a queue gets full?
- A: Python's `Queue` is unbounded by default. In production, we'd set a maxsize and handle the `Full` exception (drop messages or disconnect the slow client).

#### Concurrency
- Q: Why one thread per client instead of async I/O?
- A: Thread-per-client is simpler to understand and implement, aligning with course objectives. For 10-50 clients, the overhead is negligible. For thousands of clients, `asyncio` or `epoll` would be more efficient.

- Q: How do you prevent race conditions on shared state?
- A: `threading.Lock` protects all reads/writes to SharedState. The lock is held briefly (JSON serialisation) and released immediately.

- Q: What's the GIL and how does it affect your server?
- A: Python's Global Interpreter Lock means only one thread runs Python bytecode at a time. However, I/O operations (socket.recv, socket.send) release the GIL, so our server effectively parallelises I/O-bound work.

#### File Transfer
- Q: Why relay files through the server instead of direct P2P?
- A: Simplifies NAT traversal (no need for hole punching), maintains security (all traffic encrypted through server), and allows server to enforce file size limits.

- Q: How do you verify file integrity?
- A: Sender computes SHA-256 of the entire file before sending. After all chunks are received, the receiver computes SHA-256 of reassembled data and compares. Mismatch = transfer failed.

- Q: What happens if a chunk is lost?
- A: TCP guarantees delivery, so chunks won't be lost. If the connection drops mid-transfer, the transfer fails and both parties are notified.

#### Protocol Design
- Q: Why length-prefixed messages?
- A: TCP is a byte stream with no message boundaries. The 4-byte length prefix tells the receiver exactly how many bytes to read for each message, preventing framing issues.

- Q: Why JSON over binary format?
- A: JSON is human-readable (easy to debug with Wireshark), widely supported, and sufficient for our message sizes. Binary (e.g., Protocol Buffers) would be more efficient but adds complexity.

- Q: What's the maximum message size?
- A: 64 MB hard limit in the protocol. File transfers stay within 50 MB. Regular chat messages are typically < 1 KB.
