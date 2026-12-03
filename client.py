"""Silicon University — Student Support Chatbot desktop client.
Premium Tkinter UI; preserves the existing TCP line protocol.
"""
import socket
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path

UNIVERSITY_NAME = "Silicon University"
HOST = "127.0.0.1"
PORT = 5000
FONT = "Segoe UI"
PLACEHOLDER = "Ask about courses, fees, exams, hostel..."

# Royal blue + warm ivory + restrained gold.
C = {
    "blue": "#173B70", "blue_deep": "#102B50", "blue_mid": "#24518A",
    "blue_soft": "#E8EEF7", "ivory": "#F5F2EA", "paper": "#FFFEFB",
    "gold": "#D9A441", "gold_soft": "#F6EBD1", "ink": "#26364A",
    "muted": "#778397", "line": "#E2DED4", "white": "#FFFFFF",
    "user": "#173B70", "user_fg": "#FFFFFF", "bot": "#F0F2F5",
    "bot_fg": "#26364A", "green": "#238568", "red": "#C84F58",
    "amber": "#A87924", "card": "#FFFEFB", "card_hover": "#E9EFF8",
}

TOPICS = [
    ("▤", "Courses", "Programs & departments"),
    ("₹", "Fees", "Tuition & payments"),
    ("✓", "Eligibility", "Admission requirements"),
    ("★", "Scholarship", "Financial assistance"),
    ("▣", "Exams", "Exam schedules & cards"),
    ("▥", "Results", "Grades & revaluation"),
    ("⌂", "Hostel", "Accommodation & mess"),
    ("↗", "Placements", "Careers & internships"),
    ("▦", "Library", "Books & e-resources"),
    ("⇄", "Transport", "Campus bus services"),
    ("☎", "Contact", "University assistance"),
    ("?", "Help", "Available topics"),
]


class ChatApp:
    def __init__(self, root):
        self.root = root
        self.sock = None
        self.reader = None
        self.closing = False
        self.logo = None
        root.title(f"{UNIVERSITY_NAME} | Student Help Desk")
        root.geometry("1240x850")
        root.minsize(980, 700)
        root.configure(bg=C["ivory"])
        self._build_layout()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.bind("<Control-l>", lambda _e: self.clear_chat())
        root.after(180, self.entry.focus_set)
        self.connect()

    def _build_layout(self):
        shell = tk.Frame(self.root, bg=C["ivory"])
        shell.pack(fill="both", expand=True)
        self._build_sidebar(shell)
        content = tk.Frame(shell, bg=C["ivory"])
        content.pack(side="left", fill="both", expand=True)
        self._build_topbar(content)
        self._build_main(content)
        self._build_composer(content)
        self._build_footer(content)

    def _build_sidebar(self, parent):
        side = tk.Frame(parent, bg=C["blue_deep"], width=286)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)

        brand = tk.Frame(side, bg=C["blue_deep"])
        brand.pack(fill="x", padx=20, pady=(22, 19))
        logo_path = Path(__file__).with_name("silicon_logo.png")
        if logo_path.exists():
            try:
                self.logo = tk.PhotoImage(file=str(logo_path))
                factor = max(1, (max(self.logo.width(), self.logo.height()) + 79) // 80)
                if factor > 1:
                    self.logo = self.logo.subsample(factor, factor)
                tk.Label(brand, image=self.logo, bg=C["blue_deep"]).pack(side="left", padx=(0, 11))
            except tk.TclError:
                self.logo = None
        identity = tk.Frame(brand, bg=C["blue_deep"])
        identity.pack(side="left", fill="y", expand=True)
        tk.Label(identity, text="SILICON", bg=C["blue_deep"], fg=C["white"],
                 font=(FONT, 15, "bold")).pack(anchor="w", pady=(7, 0))
        tk.Label(identity, text="UNIVERSITY  •  BHUBANESWAR", bg=C["blue_deep"], fg="#C5D2E3",
                 font=(FONT, 7, "bold")).pack(anchor="w", pady=(3, 0))
        tk.Frame(side, bg="#365276", height=1).pack(fill="x", padx=20)

        tk.Label(side, text="STUDENT SERVICES", bg=C["blue_deep"], fg="#C6D2E2",
                 font=(FONT, 8, "bold")).pack(anchor="w", padx=21, pady=(19, 10))
        grid = tk.Frame(side, bg=C["blue_deep"])
        grid.pack(fill="x", padx=13)
        for i, (symbol, title, subtitle) in enumerate(TOPICS):
            # One interactive widget per tile: no nested Enter/Leave bindings,
            # which avoids pointer-boundary flicker in Tkinter.
            tile = tk.Button(
                grid, text=f"{symbol}   {title}\n     {subtitle}",
                command=lambda q=title: self.send(q),
                anchor="w", justify="left", wraplength=112,
                bg=C["card"], fg=C["ink"], activebackground=C["card_hover"],
                activeforeground=C["blue"], disabledforeground=C["muted"],
                font=(FONT, 8, "bold"), relief="flat", bd=0,
                highlightthickness=1, highlightbackground="#D8DFE9",
                highlightcolor=C["gold"], cursor="hand2", padx=9, pady=9,
                takefocus=True,
            )
            tile.grid(row=i // 2, column=i % 2, sticky="nsew", padx=4, pady=4, ipady=3)
            tile.bind("<Enter>", lambda _e, b=tile: b.configure(bg=C["card_hover"]))
            tile.bind("<Leave>", lambda _e, b=tile: b.configure(bg=C["card"]))
        grid.columnconfigure(0, weight=1, uniform="service")
        grid.columnconfigure(1, weight=1, uniform="service")

        spacer = tk.Frame(side, bg=C["blue_deep"])
        spacer.pack(fill="both", expand=True)
        note = tk.Frame(side, bg="#1A3A63", padx=14, pady=12)
        note.pack(fill="x", padx=14, pady=(8, 13))
        tk.Label(note, text="NEED ASSISTANCE?", bg="#1A3A63", fg="#F3E7CB",
                 font=(FONT, 8, "bold")).pack(anchor="w")
        tk.Label(note, text="Choose a service or type your question below.",
                 bg="#1A3A63", fg="#D4DFEC", font=(FONT, 8),
                 wraplength=220, justify="left").pack(anchor="w", pady=(5, 0))
        tk.Label(side, text="SILICON UNIVERSITY", bg=C["blue_deep"], fg="#9EACC0",
                 font=(FONT, 7, "bold")).pack(anchor="w", padx=21, pady=(0, 15))

    def _build_topbar(self, parent):
        top = tk.Frame(parent, bg=C["paper"], height=70,
                       highlightthickness=1, highlightbackground=C["line"])
        top.pack(fill="x")
        top.pack_propagate(False)
        left = tk.Frame(top, bg=C["paper"])
        left.pack(side="left", padx=27, pady=13)
        tk.Label(left, text="Student Help Desk", bg=C["paper"], fg=C["ink"],
                 font=(FONT, 14, "bold")).pack(anchor="w")
        tk.Label(left, text="Silicon University  /  Student support", bg=C["paper"],
                 fg=C["muted"], font=(FONT, 8)).pack(anchor="w", pady=(2, 0))
        right = tk.Frame(top, bg=C["paper"])
        right.pack(side="right", padx=25)
        self.connection_label = tk.Label(right, text="● CONNECTING", bg=C["gold_soft"],
                                         fg=C["amber"], font=(FONT, 8, "bold"), padx=12, pady=7)
        self.connection_label.pack()

    def _build_main(self, parent):
        area = tk.Frame(parent, bg=C["ivory"])
        area.pack(fill="both", expand=True, padx=23, pady=(18, 11))
        hero = tk.Frame(area, bg=C["blue"], padx=21, pady=15)
        hero.pack(fill="x", pady=(0, 13))
        tk.Label(hero, text="SILICON UNIVERSITY  •  BHUBANESWAR", bg=C["blue"],
                 fg="#DCE6F2", font=(FONT, 8, "bold")).pack(anchor="w")
        tk.Label(hero, text="How can we help you today?", bg=C["blue"],
                 fg=C["white"], font=(FONT, 19, "bold")).pack(anchor="w", pady=(4, 0))

        self.chat_card = tk.Frame(area, bg=C["paper"], highlightthickness=1,
                                  highlightbackground=C["line"])
        self.chat_card.pack(fill="both", expand=True)
        head = tk.Frame(self.chat_card, bg=C["paper"])
        head.pack(fill="x", padx=18, pady=11)
        tk.Label(head, text="CONVERSATION", bg=C["paper"], fg=C["ink"],
                 font=(FONT, 9, "bold")).pack(side="left")
        tk.Label(head, text="Student assistance", bg=C["paper"], fg=C["muted"],
                 font=(FONT, 8)).pack(side="right")
        tk.Frame(self.chat_card, bg=C["line"], height=1).pack(fill="x")

        body = tk.Frame(self.chat_card, bg=C["paper"])
        body.pack(fill="both", expand=True, padx=13, pady=9)
        self.canvas = tk.Canvas(body, bg=C["paper"], highlightthickness=0, bd=0)
        scroll = tk.Scrollbar(body, orient="vertical", command=self.canvas.yview,
                              relief="flat", bd=0)
        self.messages = tk.Frame(self.canvas, bg=C["paper"])
        self.messages.bind("<Configure>", lambda _e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas_window = self.canvas.create_window((0, 0), window=self.messages, anchor="nw")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.canvas.bind("<Configure>", self._resize_message_area)
        self.canvas.bind_all("<MouseWheel>", self._mousewheel)
        self._add_welcome()

    def _add_welcome(self):
        # One concise opening message only; the TCP handshake is suppressed below.
        self._add_message("bot", "Welcome to Silicon University.")

    def _resize_message_area(self, event):
        self.canvas.itemconfigure(self.canvas_window, width=event.width)

    def _mousewheel(self, event):
        if self.canvas.winfo_exists():
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _build_composer(self, parent):
        area = tk.Frame(parent, bg=C["ivory"])
        area.pack(fill="x", padx=23, pady=(0, 4))
        tk.Label(area, text="YOUR MESSAGE", bg=C["ivory"], fg=C["muted"],
                 font=(FONT, 8, "bold")).pack(anchor="w", pady=(0, 6))
        shell = tk.Frame(area, bg=C["paper"], highlightthickness=1,
                         highlightbackground="#D8D2C6")
        shell.pack(fill="x")
        self.entry = tk.Entry(shell, font=(FONT, 11), bg=C["paper"], fg=C["ink"],
                              insertbackground=C["blue"], relief="flat", bd=0)
        self.entry.pack(side="left", fill="x", expand=True, padx=(15, 8), pady=14)
        self.entry.insert(0, PLACEHOLDER)
        self.entry.configure(fg="#9AA3AF")
        self.entry.bind("<FocusIn>", self._entry_focus_in)
        self.entry.bind("<FocusOut>", self._entry_focus_out)
        self.entry.bind("<Return>", lambda _e: self.send())
        self.entry.bind("<KeyRelease>", self._update_send_state)
        self.send_btn = tk.Button(shell, text="Send  ➤", command=self.send,
                                  bg=C["blue"], fg=C["white"], activebackground=C["blue_mid"],
                                  activeforeground=C["white"], font=(FONT, 9, "bold"),
                                  relief="flat", bd=0, cursor="hand2", padx=19, pady=10,
                                  state="disabled", disabledforeground="#D4DCE8")
        self.send_btn.pack(side="right", padx=7, pady=7)
        self.send_btn.bind("<Enter>", lambda _e: self.send_btn.configure(
            bg=C["blue_mid"] if str(self.send_btn["state"]) != "disabled" else C["blue"]))
        self.send_btn.bind("<Leave>", lambda _e: self.send_btn.configure(bg=C["blue"]))

    def _build_footer(self, parent):
        bar = tk.Frame(parent, bg=C["ivory"])
        bar.pack(fill="x", padx=23, pady=(5, 11))
        tk.Label(bar, text="Silicon University  •  Bhubaneswar, Odisha", bg=C["ivory"],
                 fg=C["muted"], font=(FONT, 8)).pack(side="left")
        tk.Button(bar, text="Reconnect", command=self.connect, bg=C["ivory"],
                  fg=C["blue"], activebackground=C["blue_soft"], font=(FONT, 8, "bold"),
                  relief="flat", bd=0, cursor="hand2").pack(side="right", padx=(12, 0))
        tk.Button(bar, text="Clear chat", command=self.clear_chat, bg=C["ivory"],
                  fg=C["muted"], activebackground=C["blue_soft"], font=(FONT, 8),
                  relief="flat", bd=0, cursor="hand2").pack(side="right")

    def _entry_focus_in(self, _event):
        if self.entry.get() == PLACEHOLDER:
            self.entry.delete(0, "end")
            self.entry.configure(fg=C["ink"])

    def _entry_focus_out(self, _event):
        if not self.entry.get().strip():
            self.entry.insert(0, PLACEHOLDER)
            self.entry.configure(fg="#9AA3AF")

    def _update_send_state(self, _event=None):
        value = self.entry.get().strip()
        enabled = self.sock is not None and value and value != PLACEHOLDER
        self.send_btn.configure(state="normal" if enabled else "disabled")

    # Existing TCP client behaviour retained.
    def connect(self):
        if self.sock is not None or self.closing:
            return
        self.connection_label.configure(text="● CONNECTING", fg=C["amber"], bg=C["gold_soft"])
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(4)
            sock.connect((HOST, PORT))
            sock.settimeout(None)
            reader = sock.makefile("r", encoding="utf-8", errors="replace")
            self.sock, self.reader = sock, reader
        except OSError:
            self.sock = None
            self.connection_label.configure(text="● OFFLINE", fg=C["red"], bg="#F8E9E8")
            self._add_message("system", f"Unable to connect to {HOST}:{PORT}. Start server.py, then select Reconnect.")
            self._update_send_state()
            return
        self.connection_label.configure(text="● BOT CONNECTED", fg=C["green"], bg="#E7F2EC")
        self._update_send_state()
        threading.Thread(target=self.listen, args=(sock, reader), daemon=True).start()

    def listen(self, sock, reader):
        try:
            for line in reader:
                message = line.strip()
                if message:
                    # The server greeting is a protocol handshake, not a chat reply.
                    if message.startswith("Connected to Silicon University Student Support."):
                        continue
                    self.root.after(0, self._add_message, "bot", message)
        except (OSError, ValueError):
            pass
        if not self.closing:
            self.root.after(0, self.on_disconnect, sock)

    def send(self, text=None):
        if self.sock is None:
            return
        if text is None:
            msg = self.entry.get().strip()
            if msg == PLACEHOLDER:
                msg = ""
        else:
            msg = text.strip()
        if not msg:
            return
        if text is None:
            self.entry.delete(0, "end")
        self._add_message("you", msg)
        try:
            self.sock.sendall((msg + "\n").encode("utf-8"))
        except OSError:
            self.on_disconnect(self.sock)
            return
        self.entry.focus_set()
        self._update_send_state()

    def _add_message(self, kind, message):
        if self.closing or not self.messages.winfo_exists():
            return
        if kind == "system":
            row = tk.Frame(self.messages, bg=C["paper"])
            row.pack(fill="x", pady=8)
            tk.Label(row, text=message, bg=C["gold_soft"], fg="#80601F",
                     font=(FONT, 8), padx=13, pady=8, wraplength=620,
                     justify="left").pack(anchor="center")
        else:
            is_user = kind == "you"
            row = tk.Frame(self.messages, bg=C["paper"])
            row.pack(fill="x", pady=6)
            side = "right" if is_user else "left"
            bg = C["user"] if is_user else C["bot"]
            fg = C["user_fg"] if is_user else C["bot_fg"]
            pad = (100, 3) if is_user else (3, 100)
            bubble = tk.Frame(row, bg=bg, padx=15, pady=11,
                              highlightthickness=1,
                              highlightbackground="#315789" if is_user else "#E1E4E9")
            bubble.pack(side=side, padx=pad)
            tk.Label(bubble, text="YOU" if is_user else "SILICON ASSISTANT",
                     bg=bg, fg="#E0E9F5" if is_user else C["blue"],
                     font=(FONT, 7, "bold")).pack(anchor="w")
            tk.Label(bubble, text=message, bg=bg, fg=fg, font=(FONT, 9),
                     justify="left", wraplength=600, anchor="w").pack(anchor="w", pady=(4, 0))
            tk.Label(row, text=datetime.now().strftime("%I:%M %p"),
                     bg=C["paper"], fg="#9AA3AF", font=(FONT, 7)).pack(side=side, padx=pad)
        self.root.after(30, lambda: self.canvas.yview_moveto(1.0))

    def on_disconnect(self, sock=None):
        if sock is not None and sock is not self.sock:
            return
        old = self.sock
        self.sock = None
        self.reader = None
        if old:
            try:
                old.close()
            except OSError:
                pass
            self._add_message("system", "Connection closed. Start the server and reconnect when ready.")
        self.connection_label.configure(text="● OFFLINE", fg=C["red"], bg="#F8E9E8")
        self._update_send_state()

    def clear_chat(self):
        for widget in self.messages.winfo_children():
            widget.destroy()
        self._add_welcome()

    def on_close(self):
        self.closing = True
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self.sock.close()
            except OSError:
                pass
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    ChatApp(root)
    root.mainloop()
