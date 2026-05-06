"""
=============================================================
  Multi-Threaded Dictionary Server
  COMP/DIST Systems — Midsem Assignment 1
=============================================================
  Architecture:
    - TCP server using Python's socket + threading modules
    - Thread-per-client model
    - Thread-safe dictionary access via RLock
    - JSON file persistence (auto-save on mutations)
    - Custom wire protocol over raw TCP
=============================================================
"""

import socket
import threading
import json
import os
import logging
import time
from datetime import datetime

#  Configuration 
HOST = "0.0.0.0"
PORT = 5555
DICT_FILE = os.path.join(os.path.dirname(__file__), "dictionary.json")
MAX_CONNECTIONS = 50
BUFFER_SIZE = 4096

#  Logging setup 
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(threadName)s] %(levelname)s — %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("DictServer")



#  DictionaryStore — thread-safe, persistent

class DictionaryStore:
    """Thread-safe dictionary backed by a JSON file."""

    def __init__(self, filepath: str):
        self._lock = threading.RLock()   # reentrant lock for nested calls
        self._filepath = filepath
        self._data: dict[str, str] = {}
        self._load()

    # Persistence 
    def _load(self):
        if os.path.exists(self._filepath):
            with open(self._filepath, "r") as f:
                self._data = json.load(f)
            log.info(f"Loaded {len(self._data)} words from {self._filepath}")
        else:
            log.warning("No dictionary file found — starting with empty store.")

    def _save(self):
        """Persist to disk. Must be called while lock is held."""
        with open(self._filepath, "w") as f:
            json.dump(self._data, f, indent=4, sort_keys=True)

    #  Public API (all thread-safe) 
    def query(self, word: str) -> dict:
        word = word.strip().lower()
        with self._lock:
            if word in self._data:
                return {"status": "ok", "word": word, "meaning": self._data[word]}
            return {"status": "not_found", "word": word, "message": f"'{word}' not found in dictionary."}

    def add(self, word: str, meaning: str) -> dict:
        word = word.strip().lower()
        meaning = meaning.strip()
        if not word or not meaning:
            return {"status": "error", "message": "Word and meaning cannot be empty."}
        with self._lock:
            existed = word in self._data
            self._data[word] = meaning
            self._save()
            action = "updated" if existed else "added"
            return {"status": "ok", "message": f"'{word}' {action} successfully."}

    def delete(self, word: str) -> dict:
        word = word.strip().lower()
        with self._lock:
            if word not in self._data:
                return {"status": "not_found", "message": f"'{word}' not found — nothing to delete."}
            del self._data[word]
            self._save()
            return {"status": "ok", "message": f"'{word}' deleted successfully."}

    def search(self, prefix: str) -> dict:
        prefix = prefix.strip().lower()
        with self._lock:
            matches = {w: m for w, m in self._data.items() if w.startswith(prefix)}
        if matches:
            return {"status": "ok", "matches": matches, "count": len(matches)}
        return {"status": "not_found", "message": f"No words found starting with '{prefix}'."}

    def list_all(self) -> dict:
        with self._lock:
            return {"status": "ok", "words": sorted(self._data.keys()), "count": len(self._data)}

    def stats(self) -> dict:
        with self._lock:
            return {
                "status": "ok",
                "total_words": len(self._data),
                "active_clients": active_clients,
                "total_requests": total_requests,
                "server_uptime": str(datetime.now() - server_start).split(".")[0],
            }



#  Client Handler — runs in its own thread

def handle_client(conn: socket.socket, addr: tuple, store: DictionaryStore):
    global active_clients, total_requests
    client_id = f"{addr[0]}:{addr[1]}"
    log.info(f"Client connected: {client_id}")

    with threading.Lock():
        active_clients += 1

    try:
        # Send welcome banner
        _send(conn, {"status": "connected", "message": "Welcome to the Multi-Threaded Dictionary Server!", "version": "1.0"})

        while True:
            raw = conn.recv(BUFFER_SIZE)
            if not raw:
                break  # client disconnected

            try:
                request = json.loads(raw.decode("utf-8").strip())
            except json.JSONDecodeError:
                _send(conn, {"status": "error", "message": "Invalid JSON request."})
                continue

            cmd = request.get("cmd", "").lower()
            with threading.Lock():
                total_requests += 1

            log.info(f"[{client_id}] cmd={cmd!r} args={request}")

            # Route commands 
            if cmd == "query":
                response = store.query(request.get("word", ""))

            elif cmd == "add":
                response = store.add(request.get("word", ""), request.get("meaning", ""))

            elif cmd == "delete":
                response = store.delete(request.get("word", ""))

            elif cmd == "search":
                response = store.search(request.get("prefix", ""))

            elif cmd == "list":
                response = store.list_all()

            elif cmd == "stats":
                response = store.stats()

            elif cmd == "quit":
                _send(conn, {"status": "ok", "message": "Goodbye!"})
                break

            else:
                response = {"status": "error", "message": f"Unknown command '{cmd}'. Valid: query, add, delete, search, list, stats, quit."}

            _send(conn, response)

    except (ConnectionResetError, BrokenPipeError):
        log.warning(f"Client {client_id} disconnected abruptly.")
    finally:
        with threading.Lock():
            active_clients -= 1
        conn.close()
        log.info(f"Client disconnected: {client_id}")


def _send(conn: socket.socket, data: dict):
    payload = (json.dumps(data) + "\n").encode("utf-8")
    conn.sendall(payload)



#  Server Entry Point

active_clients = 0
total_requests = 0
server_start = datetime.now()


def start_server():
    store = DictionaryStore(DICT_FILE)

    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((HOST, PORT))
    server_sock.listen(MAX_CONNECTIONS)

    log.info("=" * 55)
    log.info(f"  Dictionary Server running on {HOST}:{PORT}")
    log.info(f"  Dictionary: {DICT_FILE}")
    log.info(f"  Max connections: {MAX_CONNECTIONS}")
    log.info("=" * 55)

    try:
        while True:
            conn, addr = server_sock.accept()
            t = threading.Thread(
                target=handle_client,
                args=(conn, addr, store),
                name=f"Client-{addr[1]}",
                daemon=True,
            )
            t.start()
            log.info(f"Active threads: {threading.active_count() - 1}")
    except KeyboardInterrupt:
        log.info("Server shutting down.")
    finally:
        server_sock.close()


if __name__ == "__main__":
    start_server()
