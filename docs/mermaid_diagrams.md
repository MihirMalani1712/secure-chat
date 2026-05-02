# SecureChat -- Mermaid Diagrams

Paste each code block into https://mermaid.live to render and export as PNG/SVG for the PPT.

---

## 1. System Architecture Diagram

```mermaid
graph TB
    subgraph Clients
        C1["Client 1"]
        C2["Client 2"]
        CN["Client N"]
    end

    subgraph Server["SecureChat Server"]
        TLS["TLS Listener<br/>(port 9443)"]
        AUTH["Auth Module<br/>(bcrypt + sessions)"]
        RM["Room Manager<br/>(create/join/leave)"]
        ROUTER["Message Router<br/>(dispatch by type)"]
        MB["Message Bus<br/>(IPC Queue per client)"]
        FH["File Transfer<br/>Handler"]
        SHM["Shared Memory<br/>(User & Room State)"]
    end

    C1 <-->|"TLS/TCP"| TLS
    C2 <-->|"TLS/TCP"| TLS
    CN <-->|"TLS/TCP"| TLS

    TLS --> AUTH
    TLS --> ROUTER
    AUTH --> SHM
    ROUTER --> RM
    ROUTER --> FH
    RM --> MB
    RM --> SHM
    FH --> MB
    MB --> SHM

    style Server fill:#f0f4ff,stroke:#3366cc,stroke-width:2px
    style TLS fill:#d4edda,stroke:#28a745
    style AUTH fill:#fff3cd,stroke:#ffc107
    style ROUTER fill:#cce5ff,stroke:#004085
    style MB fill:#f8d7da,stroke:#721c24
    style SHM fill:#e2d5f1,stroke:#6f42c1
    style RM fill:#d1ecf1,stroke:#0c5460
    style FH fill:#fde8d0,stroke:#e67e22
```

---

## 2. Thread Model Diagram

```mermaid
graph TB
    subgraph ServerProcess["Server Process"]
        MT["Main Thread<br/>(Accept Loop)"]
        
        subgraph CH1["Client Handler Thread 1"]
            R1["Reader Thread<br/>(socket → router)"]
            W1["Writer Thread<br/>(queue → socket)"]
        end
        
        subgraph CH2["Client Handler Thread 2"]
            R2["Reader Thread"]
            W2["Writer Thread"]
        end
        
        subgraph CHN["Client Handler Thread N"]
            RN["Reader Thread"]
            WN["Writer Thread"]
        end
        
        FTP["File Transfer<br/>Thread Pool<br/>(4 workers)"]
    end

    subgraph ClientProcess["Client Process"]
        CMT["Main Thread<br/>(stdin → send)"]
        CRT["Receiver Thread<br/>(socket → display)"]
    end

    MT -->|"spawns"| CH1
    MT -->|"spawns"| CH2
    MT -->|"spawns"| CHN

    style ServerProcess fill:#f0f4ff,stroke:#3366cc,stroke-width:2px
    style ClientProcess fill:#f0fff0,stroke:#28a745,stroke-width:2px
    style MT fill:#d4edda,stroke:#28a745
    style FTP fill:#fde8d0,stroke:#e67e22
```

---

## 3. Wire Protocol Frame Diagram

```mermaid
block-beta
    columns 2
    A["Header (4 bytes)<br/>uint32 Big-Endian<br/>= length of JSON"]:1
    B["Payload (variable)<br/>UTF-8 JSON<br/>{type, from, to, payload, timestamp}"]:1

    style A fill:#cce5ff,stroke:#004085
    style B fill:#d4edda,stroke:#28a745
```

---

## 4. Sequence Diagram: Authentication Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant AUTH as Auth Module
    participant SHM as Shared Memory
    participant BUS as Message Bus

    C->>S: Connect (TLS Handshake)
    S-->>C: TLS Established

    C->>S: AUTH_LOGIN {username, password}
    S->>AUTH: verify credentials
    AUTH->>AUTH: bcrypt.checkpw(password, stored_hash)
    AUTH-->>S: success + session token

    S-->>C: AUTH_RESPONSE {success: true, token}

    S->>SHM: add_user(username, addr)
    S->>BUS: register(username) → new Queue
    S->>SHM: join #general

    S-->>C: SYS {Welcome, username! You are in #general}

    S->>BUS: broadcast to #general members
    Note over BUS: "username is now online"
```

---

## 5. Sequence Diagram: Chat Message Flow

```mermaid
sequenceDiagram
    participant A as Alice (Client)
    participant S as Server (Router)
    participant SHM as Shared Memory
    participant BUS as Message Bus
    participant B as Bob (Client)

    A->>S: CHAT_MSG {text: "Hello everyone!"}
    S->>SHM: get_user_room("alice") → "#general"
    S->>SHM: get_room_members("#general") → [alice, bob]
    S->>BUS: enqueue("bob", CHAT_MSG)
    Note over S: Exclude sender (alice)
    BUS-->>B: Writer thread dequeues
    B-->>B: Display: "#general alice: Hello everyone!"
```

---

## 6. Sequence Diagram: Private Message Flow

```mermaid
sequenceDiagram
    participant A as Alice (Client)
    participant S as Server (Router)
    participant SHM as Shared Memory
    participant BUS as Message Bus
    participant B as Bob (Client)

    A->>S: PRIVATE_MSG {to: "bob", text: "Hey, secret!"}
    S->>SHM: is_online("bob") → true
    S->>BUS: enqueue("bob", PRIVATE_MSG)
    S-->>A: SYS {[PM to bob]: Hey, secret!}
    BUS-->>B: Writer thread dequeues
    B-->>B: Display: "[PM from alice]: Hey, secret!"
```

---

## 7. Sequence Diagram: File Transfer Flow

```mermaid
sequenceDiagram
    participant Sender as Sender (Client)
    participant S as Server (File Handler)
    participant BUS as Message Bus
    participant Receiver as Receiver (Client)

    Sender->>S: FILE_REQ {to, filename, filesize, checksum}
    S->>S: Store pending metadata
    S->>BUS: enqueue(receiver, FILE_REQ)
    BUS-->>Receiver: "alice wants to send 'report.pdf' (25.3 KB)"

    Note over Receiver: User types /accept <transfer_id>
    Receiver->>S: FILE_ACCEPT {transfer_id}
    S->>BUS: enqueue(sender, FILE_ACCEPT)
    BUS-->>Sender: "File transfer accepted. Sending..."

    loop For each 8KB chunk
        Sender->>S: FILE_DATA {transfer_id, chunk_index, data (base64)}
        S->>BUS: enqueue(receiver, FILE_DATA)
        BUS-->>Receiver: chunk stored by index
    end

    Sender->>S: FILE_DONE {transfer_id, checksum (SHA-256)}
    S->>BUS: enqueue(receiver, FILE_DONE)
    BUS-->>Receiver: "File transfer complete. Verifying..."

    Receiver->>Receiver: Reassemble chunks, compute SHA-256
    alt Checksum matches
        Receiver->>S: FILE_ACK {transfer_id, status: "completed"}
        S->>BUS: enqueue(sender, FILE_ACK)
        S->>BUS: enqueue(receiver, FILE_ACK)
        Note over Sender,Receiver: "File transfer: completed"
    else Checksum mismatch
        Receiver->>S: FILE_ACK {transfer_id, status: "failed"}
        Note over Sender,Receiver: "File integrity check FAILED"
    end
```

---

## 8. Sequence Diagram: Room Operations Flow

```mermaid
sequenceDiagram
    participant A as Alice (Client)
    participant S as Server (Router)
    participant RM as Room Manager
    participant SHM as Shared Memory
    participant BUS as Message Bus
    participant B as Bob (Client)

    Note over A: /create dev
    A->>S: CMD {cmd: "create", args: "dev"}
    S->>RM: create_room("#dev", "alice")
    RM->>SHM: create_room("#dev")
    S-->>A: CMD_RESPONSE {Room #dev created.}

    Note over A: /join dev
    A->>S: CMD {cmd: "join", args: "dev"}
    S->>RM: join_room("alice", "#dev")
    RM->>SHM: join_room("alice", "#dev")
    RM->>SHM: leave "#general", enter "#dev"
    S-->>A: CMD_RESPONSE {Joined #dev.}
    RM->>BUS: broadcast to #dev: "alice has joined #dev"

    Note over A: Chat in #dev
    A->>S: CHAT_MSG {text: "Hello dev team!"}
    S->>SHM: get_room_members("#dev")
    S->>BUS: broadcast to #dev members

    Note over A: /leave
    A->>S: CMD {cmd: "leave"}
    S->>RM: leave_room("alice")
    RM->>SHM: move alice → #general
    S-->>A: CMD_RESPONSE {Left #dev. You are now in #general.}
    RM->>BUS: broadcast to #dev: "alice has left #dev"
```

---

## 9. IPC Data Flow Diagram

```mermaid
flowchart LR
    subgraph ClientA["Client A (Socket)"]
        SA["Send Message"]
    end

    subgraph Server["Server"]
        RT["Reader Thread A"]
        ROUTER["Router"]
        SHM[("Shared Memory<br/>(User/Room State)")]
        Q_B["Queue[B]<br/>(Message Bus)"]
        WT["Writer Thread B"]
    end

    subgraph ClientB["Client B (Socket)"]
        RB["Receive Message"]
    end

    SA -->|"TLS"| RT
    RT --> ROUTER
    ROUTER -->|"read room/users"| SHM
    ROUTER -->|"enqueue"| Q_B
    Q_B -->|"dequeue"| WT
    WT -->|"TLS"| RB

    style SHM fill:#e2d5f1,stroke:#6f42c1
    style Q_B fill:#f8d7da,stroke:#721c24
    style ROUTER fill:#cce5ff,stroke:#004085
```

---

## 10. Component Interaction Overview

```mermaid
graph LR
    CLIENT["Client<br/>(client.py)"] -->|"TLS/TCP"| SERVER["Server<br/>(server.py)"]
    SERVER --> ROUTER["Router<br/>(router.py)"]
    ROUTER --> AUTH["Auth<br/>(auth.py)"]
    ROUTER --> ROOMS["Room Manager<br/>(room_manager.py)"]
    ROUTER --> FILES["File Handler<br/>(file_handler.py)"]
    ROOMS --> BUS["Message Bus<br/>(ipc.py)"]
    ROOMS --> SHM["Shared Memory<br/>(ipc.py)"]
    FILES --> BUS
    AUTH --> USERS[("users.json")]
    BUS --> SERVER
    CLIENT --- PROTO["Protocol<br/>(protocol.py)"]
    SERVER --- PROTO

    style CLIENT fill:#d4edda,stroke:#28a745
    style SERVER fill:#cce5ff,stroke:#004085
    style BUS fill:#f8d7da,stroke:#721c24
    style SHM fill:#e2d5f1,stroke:#6f42c1
    style USERS fill:#fff3cd,stroke:#ffc107
```
