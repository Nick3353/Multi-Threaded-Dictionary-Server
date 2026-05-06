"""
=============================================================
  Dictionary Client — Command Line Interface
=============================================================
  Usage:
    python client_cli.py [--host HOST] [--port PORT]
=============================================================
"""

import socket
import json
import argparse
import sys

HOST = "127.0.0.1"
PORT = 5555
BUFFER_SIZE = 8192

BANNER = """
╔══════════════════════════════════════════════╗
║       Multi-Threaded Dictionary Client       ║
║         Type 'help' for commands             ║
╚══════════════════════════════════════════════╝
"""

HELP_TEXT = """
  Commands:
  ─────────────────────────────────────────────
  query  <word>            — Look up a word
  add    <word> | <meaning>— Add or update a word
  delete <word>            — Delete a word
  search <prefix>          — Find words by prefix
  list                     — Show all words
  stats                    — Server statistics
  help                     — Show this help
  quit                     — Disconnect
  ─────────────────────────────────────────────
"""


def send_recv(sock: socket.socket, data: dict) -> dict:
    payload = (json.dumps(data) + "\n").encode("utf-8")
    sock.sendall(payload)
    response = b""
    while True:
        chunk = sock.recv(BUFFER_SIZE)
        response += chunk
        if response.endswith(b"\n"):
            break
    return json.loads(response.decode("utf-8").strip())


def pretty_print(response: dict):
    status = response.get("status", "")

    if status == "ok":
        if "meaning" in response:
            print(f"\n   {response['word'].upper()}")
            print(f"     {response['meaning']}\n")
        elif "matches" in response:
            print(f"\n  🔍 Found {response['count']} match(es):\n")
            for w, m in sorted(response["matches"].items()):
                print(f"  • {w:<20} {m[:70]}{'...' if len(m) > 70 else ''}")
            print()
        elif "words" in response:
            words = response["words"]
            print(f"\n  📚 Dictionary has {response['count']} words:\n")
            cols = 4
            for i in range(0, len(words), cols):
                row = words[i:i+cols]
                print("  " + "  ".join(f"{w:<18}" for w in row))
            print()
        elif "total_words" in response:
            print(f"""
   Server Statistics:
  ────────────────────────────────
  Total words       : {response['total_words']}
  Active clients    : {response['active_clients']}
  Total requests    : {response['total_requests']}
  Server uptime     : {response['server_uptime']}
  ────────────────────────────────
""")
        elif "message" in response:
            print(f"\n    {response['message']}\n")
        elif "message" in response and "Welcome" in response.get("message", ""):
            pass

    elif status == "not_found":
        print(f"\n  ❌  {response.get('message', 'Not found.')}\n")

    elif status == "error":
        print(f"\n     {response.get('message', 'Error.')}\n")

    elif status == "connected":
        print(f"\n    {response['message']} (v{response.get('version', '?')})\n")


def run_client(host: str, port: int):
    print(BANNER)
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((host, port))
        print(f"  Connected to {host}:{port}")
    except ConnectionRefusedError:
        print(f"  ✖  Could not connect to {host}:{port}. Is the server running?")
        sys.exit(1)

    # Read welcome message
    welcome = json.loads(sock.recv(BUFFER_SIZE).decode("utf-8").strip())
    pretty_print(welcome)

    while True:
        try:
            line = input("  dict> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n  Disconnecting...")
            send_recv(sock, {"cmd": "quit"})
            break

        if not line:
            continue

        if line == "help":
            print(HELP_TEXT)
            continue

        parts = line.split(None, 1)
        cmd = parts[0].lower()

        if cmd == "quit":
            try:
                send_recv(sock, {"cmd": "quit"})
            except Exception:
                pass
            break

        elif cmd == "query":
            if len(parts) < 2:
                print("  Usage: query <word>")
                continue
            resp = send_recv(sock, {"cmd": "query", "word": parts[1]})

        elif cmd == "add":
            if len(parts) < 2 or "|" not in parts[1]:
                print("  Usage: add <word> | <meaning>")
                continue
            word, meaning = parts[1].split("|", 1)
            resp = send_recv(sock, {"cmd": "add", "word": word.strip(), "meaning": meaning.strip()})

        elif cmd == "delete":
            if len(parts) < 2:
                print("  Usage: delete <word>")
                continue
            resp = send_recv(sock, {"cmd": "delete", "word": parts[1]})

        elif cmd == "search":
            if len(parts) < 2:
                print("  Usage: search <prefix>")
                continue
            resp = send_recv(sock, {"cmd": "search", "prefix": parts[1]})

        elif cmd == "list":
            resp = send_recv(sock, {"cmd": "list"})

        elif cmd == "stats":
            resp = send_recv(sock, {"cmd": "stats"})

        else:
            print(f"  Unknown command '{cmd}'. Type 'help' for commands.")
            continue

        pretty_print(resp)

    sock.close()
    print("  Goodbye!\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Dictionary Client CLI")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    run_client(args.host, args.port)
