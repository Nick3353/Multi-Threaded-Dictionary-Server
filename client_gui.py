"""
=============================================================
  Dictionary Client — Graphical User Interface (Tkinter)
=============================================================
  Usage:
    python client_gui.py
=============================================================
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import socket
import json
import threading

HOST = "127.0.0.1"
PORT = 5555
BUFFER_SIZE = 8192

# ── Color Palette ──────────────────────────────────────────
BG       = "#1e1e2e"
SURFACE  = "#2a2a3e"
ACCENT   = "#7c6af7"
ACCENT2  = "#56cfb2"
TEXT     = "#e0e0f0"
MUTED    = "#888899"
SUCCESS  = "#56cfb2"
ERROR    = "#f07070"
WARNING  = "#f0c070"


class DictApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("📖 Multi-Threaded Dictionary Client")
        self.geometry("850x620")
        self.configure(bg=BG)
        self.resizable(True, True)

        self.sock = None
        self.connected = False
        self._recv_lock = threading.Lock()

        self._build_ui()
        self.after(200, self._auto_connect)

    
    #  UI Construction
    
    def _build_ui(self):
        # Top Bar
        top = tk.Frame(self, bg=ACCENT, pady=8)
        top.pack(fill="x")
        tk.Label(top, text="📖  Multi-Threaded Dictionary Server", bg=ACCENT, fg="white",
                 font=("Helvetica", 16, "bold")).pack(side="left", padx=16)
        self.status_label = tk.Label(top, text="⚪ Disconnected", bg=ACCENT, fg="white",
                                      font=("Helvetica", 10))
        self.status_label.pack(side="right", padx=16)

        #  Main pane 
        main = tk.Frame(self, bg=BG)
        main.pack(fill="both", expand=True, padx=12, pady=8)

        # Left panel — controls
        left = tk.Frame(main, bg=SURFACE, bd=0, relief="flat", width=260)
        left.pack(side="left", fill="y", padx=(0, 8))
        left.pack_propagate(False)

        self._build_controls(left)

        # Right panel — output
        right = tk.Frame(main, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        self._build_output(right)

    def _build_controls(self, parent):
        tk.Label(parent, text="COMMANDS", bg=SURFACE, fg=MUTED,
                 font=("Helvetica", 9, "bold")).pack(pady=(12, 4), padx=12, anchor="w")

        # Word input
        tk.Label(parent, text="Word", bg=SURFACE, fg=TEXT,
                 font=("Helvetica", 10)).pack(padx=12, anchor="w")
        self.word_var = tk.StringVar()
        self.word_entry = tk.Entry(parent, textvariable=self.word_var, bg="#3a3a50", fg=TEXT,
                                    insertbackground=TEXT, font=("Courier", 11), relief="flat", bd=6)
        self.word_entry.pack(fill="x", padx=12, pady=(0, 8))
        self.word_entry.bind("<Return>", lambda e: self._cmd_query())

        # Meaning input
        tk.Label(parent, text="Meaning (for Add)", bg=SURFACE, fg=TEXT,
                 font=("Helvetica", 10)).pack(padx=12, anchor="w")
        self.meaning_text = tk.Text(parent, height=4, bg="#3a3a50", fg=TEXT,
                                     insertbackground=TEXT, font=("Helvetica", 10), relief="flat", bd=6,
                                     wrap="word")
        self.meaning_text.pack(fill="x", padx=12, pady=(0, 12))

        sep = tk.Frame(parent, bg=ACCENT, height=1)
        sep.pack(fill="x", padx=12, pady=4)

        # Buttons
        buttons = [
            ("🔍  Query Word",  ACCENT,  self._cmd_query),
            ("➕  Add Word",    "#4a9f7a", self._cmd_add),
            ("🗑️  Delete Word",  "#a04a4a", self._cmd_delete),
            ("🔎  Search Prefix", "#4a6fa0", self._cmd_search),
            ("📋  List All",    "#7a5a9a", self._cmd_list),
            ("📊  Server Stats", "#5a7a6a", self._cmd_stats),
        ]
        for label, color, cmd in buttons:
            btn = tk.Button(parent, text=label, bg=color, fg="white",
                            font=("Helvetica", 10, "bold"), relief="flat", cursor="hand2",
                            activebackground=ACCENT2, activeforeground="white",
                            pady=6, command=cmd)
            btn.pack(fill="x", padx=12, pady=3)

        # Clear button
        tk.Frame(parent, bg=SURFACE, height=1).pack(fill="x", padx=12, pady=8)
        tk.Button(parent, text="🧹  Clear Output", bg=SURFACE, fg=MUTED,
                  font=("Helvetica", 9), relief="flat", cursor="hand2",
                  command=self._clear_output).pack(fill="x", padx=12)

    def _build_output(self, parent):
        tk.Label(parent, text="OUTPUT", bg=BG, fg=MUTED,
                 font=("Helvetica", 9, "bold")).pack(anchor="w", pady=(4, 2))
        self.output = scrolledtext.ScrolledText(
            parent, bg=SURFACE, fg=TEXT, font=("Courier", 11),
            relief="flat", bd=0, wrap="word", state="disabled",
            insertbackground=TEXT
        )
        self.output.pack(fill="both", expand=True)
        # Tag colours
        self.output.tag_config("ok",      foreground=SUCCESS)
        self.output.tag_config("error",   foreground=ERROR)
        self.output.tag_config("warning", foreground=WARNING)
        self.output.tag_config("heading", foreground=ACCENT2, font=("Courier", 12, "bold"))
        self.output.tag_config("muted",   foreground=MUTED)

    # ══════════════════════════════════════════════════════
    #  Networking
    # ══════════════════════════════════════════════════════
    def _auto_connect(self):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((HOST, PORT))
            self.connected = True
            self.status_label.config(text=f"🟢 Connected to {HOST}:{PORT}")
            # Read welcome
            welcome = json.loads(self.sock.recv(BUFFER_SIZE).decode("utf-8").strip())
            self._print(f"  {welcome.get('message', 'Connected!')}\n", "ok")
        except ConnectionRefusedError:
            self.status_label.config(text=" Server not reachable")
            self._print("  ✖  Could not connect to server. Start server.py first.\n", "error")

    def _send_recv(self, data: dict) -> dict | None:
        if not self.connected:
            self._print("  ✖  Not connected to server.\n", "error")
            return None
        try:
            with self._recv_lock:
                payload = (json.dumps(data) + "\n").encode("utf-8")
                self.sock.sendall(payload)
                response = b""
                while True:
                    chunk = self.sock.recv(BUFFER_SIZE)
                    response += chunk
                    if response.endswith(b"\n"):
                        break
                return json.loads(response.decode("utf-8").strip())
        except Exception as e:
            self._print(f"  ✖  Connection error: {e}\n", "error")
            self.connected = False
            self.status_label.config(text=" Disconnected")
            return None

    
    #  Commands
    
    def _cmd_query(self):
        word = self.word_var.get().strip()
        if not word:
            messagebox.showwarning("Input needed", "Please enter a word to look up.")
            return
        resp = self._send_recv({"cmd": "query", "word": word})
        if resp:
            self._render(resp)

    def _cmd_add(self):
        word    = self.word_var.get().strip()
        meaning = self.meaning_text.get("1.0", "end").strip()
        if not word or not meaning:
            messagebox.showwarning("Input needed", "Please enter both a word and its meaning.")
            return
        resp = self._send_recv({"cmd": "add", "word": word, "meaning": meaning})
        if resp:
            self._render(resp)

    def _cmd_delete(self):
        word = self.word_var.get().strip()
        if not word:
            messagebox.showwarning("Input needed", "Please enter a word to delete.")
            return
        if not messagebox.askyesno("Confirm", f"Delete '{word}' from the dictionary?"):
            return
        resp = self._send_recv({"cmd": "delete", "word": word})
        if resp:
            self._render(resp)

    def _cmd_search(self):
        prefix = self.word_var.get().strip()
        if not prefix:
            messagebox.showwarning("Input needed", "Enter a prefix to search for.")
            return
        resp = self._send_recv({"cmd": "search", "prefix": prefix})
        if resp:
            self._render(resp)

    def _cmd_list(self):
        resp = self._send_recv({"cmd": "list"})
        if resp:
            self._render(resp)

    def _cmd_stats(self):
        resp = self._send_recv({"cmd": "stats"})
        if resp:
            self._render(resp)

    
    #  Rendering
    
    def _render(self, resp: dict):
        status = resp.get("status", "")
        self._print("─" * 55 + "\n", "muted")

        if status == "ok":
            if "meaning" in resp:
                self._print(f"  📖  {resp['word'].upper()}\n", "heading")
                self._print(f"  {resp['meaning']}\n\n", "ok")
            elif "matches" in resp:
                self._print(f"  🔍  {resp['count']} match(es) found:\n", "heading")
                for w, m in sorted(resp["matches"].items()):
                    self._print(f"  • {w:<18}", "ok")
                    self._print(f"  {m[:60]}{'...' if len(m)>60 else ''}\n", "")
                self._print("\n")
            elif "words" in resp:
                words = resp["words"]
                self._print(f"  📚  {resp['count']} words in dictionary:\n\n", "heading")
                cols = 3
                for i in range(0, len(words), cols):
                    row = words[i:i+cols]
                    self._print("  " + "  ".join(f"{w:<22}" for w in row) + "\n", "ok")
                self._print("\n")
            elif "total_words" in resp:
                self._print("  📊  Server Statistics\n", "heading")
                for k, v in resp.items():
                    if k != "status":
                        self._print(f"  {k.replace('_',' ').title():<22}: {v}\n", "ok")
                self._print("\n")
            elif "message" in resp:
                self._print(f"  ✅  {resp['message']}\n\n", "ok")

        elif status == "not_found":
            self._print(f"  ❌  {resp.get('message', 'Not found.')}\n\n", "error")

        elif status == "error":
            self._print(f"  ⚠️   {resp.get('message', 'Error.')}\n\n", "warning")

    def _print(self, text: str, tag: str = ""):
        self.output.config(state="normal")
        if tag:
            self.output.insert("end", text, tag)
        else:
            self.output.insert("end", text)
        self.output.see("end")
        self.output.config(state="disabled")

    def _clear_output(self):
        self.output.config(state="normal")
        self.output.delete("1.0", "end")
        self.output.config(state="disabled")

    def destroy(self):
        if self.sock:
            try:
                self._send_recv({"cmd": "quit"})
                self.sock.close()
            except Exception:
                pass
        super().destroy()


if __name__ == "__main__":
    app = DictApp()
    app.mainloop()
