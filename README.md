# 📖 Multi-Threaded Dictionary Server

> A distributed client-server application built from scratch using raw TCP sockets and Python's threading module. Supports concurrent clients, persistent storage, prefix search, live server statistics, and two client types (CLI + GUI).

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
  - [High-Level Design](#high-level-design)
  - [Component Breakdown](#component-breakdown)
  - [Threading Model](#threading-model)
  - [Wire Protocol](#wire-protocol)
  - [Persistence Layer](#persistence-layer)
- [Request Flow](#request-flow)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Running the Server](#running-the-server)
  - [Connecting via CLI Client](#connecting-via-cli-client)
  - [Connecting via GUI Client](#connecting-via-gui-client)
- [Commands Reference](#commands-reference)
- [Remote Access (LAN)](#remote-access-lan)
- [Design Decisions](#design-decisions)
- [Known Limitations](#known-limitations)

---

## Overview

This project implements a **multi-threaded dictionary server** as part of a Distributed Systems assignment. The goal is to design and build a system where multiple clients can simultaneously connect to a remote server, query word definitions, and manage dictionary entries — all over a raw TCP connection.

The project demonstrates:

- **Socket Programming** — raw TCP with Python's `socket` module (no HTTP, no frameworks)
- **Multi-Threading** — one thread spawned per client using `threading.Thread`
- **Thread Safety** — shared dictionary protected by a `threading.RLock`
- **Persistence** — dictionary auto-saved to a JSON file on every mutation
- **Distributed Architecture** — server and clients are fully independent processes that can run on different machines

---

## Features

| Feature | Description |
|---|---|
| `query` | Look up the definition of any word |
| `add` | Add a new word or update an existing one |
| `delete` | Remove a word from the dictionary |
| `search` | Find all words that start with a given prefix |
| `list` | Return all words currently in the dictionary |
| `stats` | View live server statistics (clients, requests, uptime) |
| Multi-client | Multiple clients handled simultaneously via threads |
| Persistence | Dictionary saved to `dictionary.json` — survives restarts |
| CLI client | Full-featured terminal client with formatted output |
| GUI client | Tkinter desktop client with dark theme and interactive buttons |
| LAN access | Any device on the same network can connect |

---

## Architecture

### High-Level Design

```
┌─────────────────────────────────────────────────────────────────┐
│                        NETWORK LAYER                            │
│                      (TCP / port 5555)                          │
└───────────────────┬─────────────────────┬───────────────────────┘
                    │                     │
        ┌───────────▼──────┐   ┌──────────▼───────────┐
        │   CLI Client     │   │     GUI Client        │
        │  client_cli.py   │   │   client_gui.py       │
        │                  │   │                       │
        │  Terminal-based  │   │  Tkinter dark-theme   │
        │  prompt + output │   │  buttons + output box │
        └───────────┬──────┘   └──────────┬────────────┘
                    │                     │
                    │    TCP Socket       │
                    └──────────┬──────────┘
                               │
┌──────────────────────────────▼──────────────────────────────────┐
│                         SERVER (server.py)                       │
│                                                                  │
│   ┌────────────────────────────────────────────────────────┐    │
│   │                    Main Thread                          │    │
│   │   sock = socket(AF_INET, SOCK_STREAM)                  │    │
│   │   sock.bind(("0.0.0.0", 5555))                         │    │
│   │   sock.listen(50)                                      │    │
│   │   while True:  conn, addr = sock.accept()  ──────────┐ │    │
│   └───────────────────────────────────────────────────────│─┘   │
│                                                           │      │
│   ┌───────────────────────────────────────────────────────▼──┐  │
│   │                   Thread Pool                             │  │
│   │                                                           │  │
│   │   Thread-1 (Client A)   Thread-2 (Client B)   Thread-N   │  │
│   │   handle_client()       handle_client()        ...        │  │
│   │        │                     │                            │  │
│   └────────┼─────────────────────┼────────────────────────────┘  │
│            │                     │                               │
│   ┌────────▼─────────────────────▼────────────────────────────┐  │
│   │                  DictionaryStore                           │  │
│   │                                                           │  │
│   │   self._data = { "socket": "An endpoint...", ... }       │  │
│   │   self._lock = threading.RLock()                         │  │
│   │                                                           │  │
│   │   def query()   → acquire lock → read  → release lock    │  │
│   │   def add()     → acquire lock → write → save → release  │  │
│   │   def delete()  → acquire lock → write → save → release  │  │
│   │   def search()  → acquire lock → read  → release lock    │  │
│   └───────────────────────────────┬───────────────────────────┘  │
│                                   │  read / write                │
│                        ┌──────────▼──────────┐                   │
│                        │   dictionary.json   │                   │
│                        │   (persistent file) │                   │
│                        └─────────────────────┘                   │
└─────────────────────────────────────────────────────────────────┘
```

---

### Component Breakdown

#### `server.py` — The Server

The server is the heart of the system. It has three responsibilities:

**1. Accepting connections (Main Thread)**

The main thread runs an infinite `accept()` loop. Every time a new client connects, it does not handle the client itself — instead it immediately spawns a new daemon thread dedicated to that client and goes back to listening.

```python
while True:
    conn, addr = server_sock.accept()       # blocks until a client connects
    t = threading.Thread(
        target=handle_client,
        args=(conn, addr, store),
        daemon=True                         # thread dies if server exits
    )
    t.start()
```

**2. Handling clients (Per-Client Thread)**

Each client gets its own `handle_client()` thread. This thread:
- Sends a welcome message to the client
- Enters its own `recv()` loop to read requests
- Parses the JSON request and routes it to the correct `DictionaryStore` method
- Sends the JSON response back
- Cleans up when the client disconnects

Because every client has its own thread, one slow client cannot block another.

**3. DictionaryStore (Shared Resource)**

`DictionaryStore` is the shared state. All client threads read and write to the same instance. To prevent race conditions, every operation acquires an `RLock` before touching `self._data`.

---

#### `client_cli.py` — Terminal Client

A command-line client that connects to the server over TCP and provides a `dict>` prompt. Users type commands and see formatted responses. Supports all server commands. Can be pointed at any host with `--host` and `--port` flags.

#### `client_gui.py` — GUI Client (Tkinter)

A desktop GUI client with a dark theme. Features a sidebar with clickable buttons for each command and a scrollable output panel. Automatically connects to the server on startup and displays responses with colour-coded formatting.

#### `dictionary.json` — Persistent Store

A plain JSON file used as the dictionary database. Pre-loaded with 25 computer science terms. The server loads it at startup and writes to it every time a word is added or deleted.

---

### Threading Model

```
Time ──────────────────────────────────────────────────────────────►

Main Thread   [accept]──[spawn T1]──[accept]──[spawn T2]──[accept]──►

Thread-1 (A)               [recv]──[process]──[send]──[recv]──[process]──[send]──[close]

Thread-2 (B)                              [recv]──[process]──[send]──[recv]──►

Thread-3 (C)                                                       [recv]──[process]──►
```

Key properties of this model:

- **Non-blocking acceptance** — the main thread is never occupied by client communication
- **True parallelism** — threads run concurrently (Python's GIL is released during I/O)
- **Daemon threads** — client threads are marked `daemon=True`, so they are automatically killed when the server process exits
- **No thread pool limit** beyond the OS's maximum open file descriptors (configured to 50 via `listen(50)`)

---

### Wire Protocol

All communication between clients and server uses **newline-delimited JSON over TCP**.

Every request is a JSON object followed by `\n`. Every response is a JSON object followed by `\n`. This framing allows the receiver to know exactly when a complete message has arrived.

#### Request Format

```json
{ "cmd": "<command>", "<arg1>": "<value1>", ... }
```

#### Response Format

```json
{ "status": "ok" | "not_found" | "error", ... }
```

#### Full Command/Response Table

| Command | Request JSON | Success Response |
|---|---|---|
| `query` | `{"cmd": "query", "word": "socket"}` | `{"status": "ok", "word": "socket", "meaning": "..."}` |
| `add` | `{"cmd": "add", "word": "cache", "meaning": "..."}` | `{"status": "ok", "message": "'cache' added successfully."}` |
| `delete` | `{"cmd": "delete", "word": "cache"}` | `{"status": "ok", "message": "'cache' deleted successfully."}` |
| `search` | `{"cmd": "search", "prefix": "so"}` | `{"status": "ok", "matches": {...}, "count": 2}` |
| `list` | `{"cmd": "list"}` | `{"status": "ok", "words": [...], "count": 25}` |
| `stats` | `{"cmd": "stats"}` | `{"status": "ok", "total_words": 25, "active_clients": 3, ...}` |
| `quit` | `{"cmd": "quit"}` | `{"status": "ok", "message": "Goodbye!"}` |

#### Error Responses

```json
{ "status": "not_found", "message": "'xyz' not found in dictionary." }
{ "status": "error",     "message": "Word and meaning cannot be empty." }
```

---

### Persistence Layer

```
Server startup
      │
      ▼
DictionaryStore.__init__()
      │
      ├─── dictionary.json exists? ──Yes──► json.load() into self._data
      │
      └─── No ──► start with empty dict, log warning
      │
      ▼
Server running...
      │
      ├─── query / search / list ──► RLock acquired ──► read self._data ──► release
      │
      └─── add / delete ──► RLock acquired ──► mutate self._data ──► json.dump() to file ──► release
```

The `_save()` method is always called inside the lock, making writes atomic from the perspective of other threads. If the server crashes after a write, the file on disk will contain the last committed state.

---

## Request Flow

This is the complete life of a single `query socket` request from a client:

```
CLIENT                                    SERVER
  │                                         │
  │  Connect to 10.42.8.234:5555            │
  │ ──────────────────────────────────────► │  Main Thread: accept()
  │                                         │  → spawn Thread-N(client)
  │ ◄──────────────────────────────────────  Thread-N sends welcome JSON
  │                                         │
  │  Send: {"cmd":"query","word":"socket"}\n│
  │ ──────────────────────────────────────► │
  │                                         │  Thread-N: conn.recv(4096)
  │                                         │  → json.loads(raw)
  │                                         │  → cmd = "query"
  │                                         │  → store.query("socket")
  │                                         │       │
  │                                         │       ├─ self._lock.acquire()
  │                                         │       ├─ "socket" in self._data? YES
  │                                         │       ├─ return {"status":"ok","meaning":"..."}
  │                                         │       └─ self._lock.release()
  │                                         │
  │ ◄──────────────────────────────────────  Thread-N: conn.sendall(response_json + \n)
  │                                         │
  │  {"status":"ok","word":"socket",        │
  │   "meaning":"An endpoint for..."}       │
  │                                         │
  │  (continues sending more commands...)   │
  │                                         │
  │  Send: {"cmd":"quit"}\n                 │
  │ ──────────────────────────────────────► │
  │ ◄──────────────────────────────────────  {"status":"ok","message":"Goodbye!"}
  │                                         │  Thread-N: conn.close()
  │                                         │  Thread-N exits
```

---

## Project Structure

```
dictionary-server/
│
├── server.py            ← Multi-threaded TCP server
│                           - DictionaryStore class (thread-safe, persistent)
│                           - handle_client() function (per-client thread)
│                           - start_server() entry point
│
├── client_cli.py        ← Terminal client
│                           - send_recv() helper
│                           - pretty_print() output formatter
│                           - run_client() REPL loop
│
├── client_gui.py        ← Tkinter GUI client
│                           - DictApp(tk.Tk) main application class
│                           - Dark-themed sidebar + output panel
│                           - Background thread for network I/O
│
├── dictionary.json      ← Persistent word store (auto-created/updated)
│                           - Pre-loaded with 25 CS/networking terms
│
└── README.md            ← This file
```

---

## Getting Started

### Prerequisites

- Python 3.10 or higher
- No external libraries required — uses only Python standard library (`socket`, `threading`, `json`, `tkinter`)

Verify your Python version:
```bash
python --version
```

---

### Running the Server

Clone the repository and start the server:

```bash
git clone https://github.com/YOUR_USERNAME/dictionary-server.git
cd dictionary-server
python server.py
```

You should see:

```
10:24:01 [MainThread] INFO — =======================================================
10:24:01 [MainThread] INFO —   Dictionary Server running on 0.0.0.0:5555
10:24:01 [MainThread] INFO —   Dictionary: /path/to/dictionary.json
10:24:01 [MainThread] INFO —   Max connections: 50
10:24:01 [MainThread] INFO — =======================================================
```

The server binds to `0.0.0.0` which means it accepts connections from **any interface** — localhost, LAN, etc.

To stop the server: `Ctrl + C`

---

### Connecting via CLI Client

In a new terminal window:

```bash
python client_cli.py
```

To connect to a remote server:

```bash
python client_cli.py --host 10.42.8.234 --port 5555
```

You will see the interactive prompt:

```
╔══════════════════════════════════════════════╗
║       Multi-Threaded Dictionary Client       ║
║         Type 'help' for commands             ║
╚══════════════════════════════════════════════╝

    Welcome to the Multi-Threaded Dictionary Server! (v1.0)

  dict>
```

---

### Connecting via GUI Client

```bash
python client_gui.py
```

The GUI window opens and automatically connects to `127.0.0.1:5555`. To connect to a remote server, edit the `HOST` constant at the top of `client_gui.py`.

---

## Commands Reference

### `query` — Look up a word

```
dict> query socket
```
```
   SOCKET
     An endpoint for sending or receiving data across a computer network.
```

---

### `add` — Add or update a word

Use `|` to separate the word from its meaning:

```
dict> add kernel | The core of an operating system that manages hardware resources.
```
```
   'kernel' added successfully.
```

---

### `delete` — Remove a word

```
dict> delete kernel
```
```
    'kernel' deleted successfully.
```

---

### `search` — Find words by prefix

```
dict> search so
```
```
   Found 2 match(es):

  • socket               An endpoint for sending or receiving data...
  • software             Programs and operating information used by a...
```

---

### `list` — Show all words

```
dict> list
```
```
  📚 Dictionary has 25 words:

  algorithm          bandwidth          cache
  daemon             encryption         firewall
  ...
```

---

### `stats` — Server statistics

```
dict> stats
```
```
   Server Statistics:
  ────────────────────────────────
  Total words       : 25
  Active clients    : 2
  Total requests    : 47
  Server uptime     : 0:03:21
  ────────────────────────────────
```

---

### `quit` — Disconnect

```
dict> quit
```

---

## Remote Access (LAN)

Any device on the same local network can connect to the server.

**Step 1 — Find the server machine's IP address**

On Windows:
```
ipconfig
```
Look for **IPv4 Address** under your active network adapter, e.g. `10.42.8.234`

On Mac/Linux:
```bash
ifconfig
```
Look for `inet` under `en0` or `eth0`.

**Step 2 — Allow port 5555 through the firewall**

On Windows (run Command Prompt as Administrator):
```
netsh advfirewall firewall add rule name="Dictionary Server" dir=in action=allow protocol=TCP localport=5555
```

On Linux:
```bash
sudo ufw allow 5555
```

**Step 3 — Connect from another device**

```bash
python client_cli.py --host 10.42.8.234 --port 5555
```

To demonstrate multi-threading, open several terminal windows on different machines and connect simultaneously — each client will be served by its own independent thread.

---

## Design Decisions

### Why `RLock` instead of `Lock`?

A regular `Lock` cannot be acquired twice by the same thread — doing so causes a deadlock. An `RLock` (reentrant lock) allows the same thread to acquire it multiple times safely. This matters because `add()` and `delete()` call `_save()` internally, and both need the lock held the entire time.

### Why thread-per-client instead of a thread pool?

Thread-per-client is simpler to reason about and sufficient for this scale. Each client gets its own isolated thread with no queuing delay. A thread pool would be more memory-efficient under very high concurrency (thousands of clients), but is unnecessary here.

### Why JSON over raw TCP instead of HTTP?

HTTP adds overhead (headers, status lines, request methods) that isn't needed for a direct client-server application. Raw TCP with JSON gives full control over the protocol and keeps the implementation simple and educational. The `\n` delimiter provides reliable message framing without needing a length prefix.

### Why auto-save on every mutation instead of periodic snapshots?

Simplicity and correctness. Every `add` and `delete` immediately writes to disk. This means no data is lost between saves. The performance cost is negligible for dictionary-scale data.

---

## Known Limitations

- **No authentication** — any device on the network can connect and modify the dictionary
- **No TLS/encryption** — data is sent in plaintext over the network
- **Single dictionary file** — all clients share one global dictionary; no per-user namespaces
- **In-memory dictionary** — the entire dictionary is loaded into RAM; not suitable for very large datasets
- **Python GIL** — true CPU parallelism is limited by Python's Global Interpreter Lock; however, since this is I/O-bound (network), threads still run concurrently in practice

---

## License

MIT License — free to use, modify, and distribute.