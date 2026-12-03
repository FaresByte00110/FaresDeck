"""Fares Deck main window (Tkinter, dark theme).

Layout:
- Header: branding, connection status pill, COM port, Connect/Disconnect.
- Dashboard: device card, potentiometer card (live value + bar), activity log.
- Button panel: one card per configured button; a physical press flashes
  the matching card; clicking a card opens its editor.
- Bottom bar: Settings, Diagnostics, and (in demo mode) simulator controls.

Serial events arrive on the reader thread and are marshalled into the UI
thread through an EventQueue polled with after().
"""

import os
import tkinter as tk
from tkinter import messagebox

from .. import __version__, actions as actions_mod, config as config_mod
from ..pot import PotentiometerProcessor
from ..serial_comm import EventQueue, SerialManager
from ..simulator import FakeArduino
from .. import win32util
from . import dialogs, theme

ACTIVITY_LIMIT = 200  # lines kept in the activity log


class FaresDeckApp(object):
    def __init__(self, root, config_dir=None, simulate=False):
        self.root = root
        self.root.title("Fares Deck %s" % __version__)
        self.root.configure(bg=theme.BG)
        self.root.geometry("860x640")
        self.root.minsize(760, 560)
        self.config_mgr = config_mod.ConfigManager(config_dir=config_dir)
        self.config_mgr.load()
        self.pot_proc = PotentiometerProcessor(
            self.config_mgr.data.get("pot", {}))
        self.events = EventQueue()
        self.serial_mgr = SerialManager(
            on_event=self.events.push_event,
            on_status=lambda s, d: self.events.push_status(s, d))
        self.simulator = None
        self.simulate = simulate
        self._button_cards = {}   # button id -> (frame, canvas, status label)
        self._pressed = set()
        self._activity_lines = []
        self._diag = None
        self._diag_widgets = {}
        self._build_ui()
        self._refresh_button_cards()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(50, self._poll_queue)
        if simulate:
            self._start_simulator()
        elif self.config_mgr.data.get("auto_connect", True):
            self._connect()

    # -- UI construction ---------------------------------------------------

    def _build_ui(self):
        root = self.root
        # Header.
        header = tk.Frame(root, bg=theme.BG)
        header.pack(fill="x", padx=16, pady=(14, 4))
        tk.Label(header, text="FARES DECK", bg=theme.BG, fg=theme.TEXT,
                 font=theme.FONT_TITLE).pack(side="left")
        tk.Label(header, text="Arduino macro control panel",
                 bg=theme.BG, fg=theme.TEXT_MUTED,
                 font=theme.FONT_SUBTITLE).pack(side="left", padx=(10, 0),
                                                pady=(10, 0))
        self.status_pill = tk.Label(header, text="Disconnected",
                                    bg=theme.CARD, fg=theme.TEXT_MUTED,
                                    font=theme.FONT_SMALL, padx=10, pady=4)
        self.status_pill.pack(side="right", padx=(6, 0))
        self.connect_btn = tk.Button(header, text="Connect",
                                     bg=theme.ACCENT, fg="white",
                                     activebackground=theme.ACCENT_DARK,
                                     relief="flat", padx=14, pady=4,
                                     command=self._toggle_connection)
        self.connect_btn.pack(side="right")

        # Dashboard row.
        dash = tk.Frame(root, bg=theme.BG)
        dash.pack(fill="x", padx=16, pady=8)
        self.device_card = self._card(dash, "Device")
        self.device_card.pack(side="left", fill="both", expand=True,
                              padx=(0, 6))
        self.device_label = tk.Label(self.device_card, text="Not connected",
                                     bg=theme.CARD, fg=theme.TEXT_MUTED,
                                     font=theme.FONT_BODY, justify="left",
                                     anchor="w")
        self.device_label.pack(fill="x", padx=10, pady=(0, 10))
        pot_card = self._card(dash, "Potentiometer")
        pot_card.pack(side="left", fill="both", expand=True, padx=(6, 0))
        pot_top = tk.Frame(pot_card, bg=theme.CARD)
        pot_top.pack(fill="x", padx=10, pady=(0, 4))
        self.pot_value_label = tk.Label(pot_top, text="—", bg=theme.CARD,
                                        fg=theme.ACCENT,
                                        font=("Segoe UI", 18, "bold"))
        self.pot_value_label.pack(side="left")
        self.pot_fn_label = tk.Label(pot_top, text="volume", bg=theme.CARD,
                                     fg=theme.TEXT_MUTED, font=theme.FONT_SMALL)
        self.pot_fn_label.pack(side="left", padx=(8, 0), pady=(8, 0))
        self.pot_bar = tk.Canvas(pot_card, height=14, bg=theme.BG,
                                 highlightthickness=0)
        self.pot_bar.pack(fill="x", padx=10, pady=(0, 10))

        # Button panel.
        tk.Label(root, text="Buttons — click a card to configure it",
                 bg=theme.BG, fg=theme.TEXT_MUTED,
                 font=theme.FONT_SMALL).pack(anchor="w", padx=16, pady=(4, 2))
        self.button_frame = tk.Frame(root, bg=theme.BG)
        self.button_frame.pack(fill="x", padx=16, pady=4)

        # Activity log.
        log_card = self._card(root, "Activity")
        log_card.pack(fill="both", expand=True, padx=16, pady=8)
        self.activity = tk.Text(log_card, height=7, bg=theme.ENTRY_BG,
                                fg=theme.TEXT, font=theme.FONT_MONO,
                                relief="flat", state="disabled",
                                wrap="none")
        self.activity.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # Bottom bar.
        bottom = tk.Frame(root, bg=theme.BG)
        bottom.pack(fill="x", padx=16, pady=(0, 12))
        for label, cmd in (("Settings", self._open_settings),
                           ("Diagnostics", self._open_diagnostics)):
            tk.Button(bottom, text=label, bg=theme.CARD_HOVER,
                      fg=theme.TEXT, activebackground=theme.ACCENT_DARK,
                      relief="flat", padx=14, pady=5,
                      command=cmd).pack(side="left", padx=(0, 8))
        self.sim_label = tk.Label(bottom, text="", bg=theme.BG,
                                  fg=theme.WARN, font=theme.FONT_SMALL)
        self.sim_label.pack(side="right")

    def _card(self, parent, title):
        frame = tk.Frame(parent, bg=theme.CARD,
                         highlightbackground=theme.CARD_BORDER,
                         highlightthickness=1)
        tk.Label(frame, text=title, bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_SMALL).pack(anchor="w", padx=10, pady=(8, 2))
        return frame

    def _refresh_button_cards(self):
        for widget in self.button_frame.winfo_children():
            widget.destroy()
        self._button_cards = {}
        buttons = self.config_mgr.data.get("buttons", [])
        cols = 5
        for i, btn in enumerate(buttons):
            card = tk.Frame(self.button_frame, bg=theme.CARD,
                            highlightbackground=theme.CARD_BORDER,
                            highlightthickness=1, cursor="hand2")
            card.grid(row=i // cols, column=i % cols, padx=4, pady=4,
                      sticky="nsew")
            self.button_frame.grid_columnconfigure(i % cols, weight=1)
            canvas = tk.Canvas(card, width=56, height=56, bg=theme.CARD,
                               highlightthickness=0)
            canvas.pack(pady=(10, 2))
            theme.draw_icon(canvas, btn.get("icon", "app"), 28, 28, 34,
                            theme.ACCENT if btn.get("enabled", True)
                            else theme.DISABLED)
            name = tk.Label(card, text=btn.get("name", "Button"),
                            bg=theme.CARD, fg=theme.TEXT,
                            font=theme.FONT_CARD_TITLE, wraplength=130)
            name.pack(padx=6)
            desc = tk.Label(card,
                            text=actions_mod.describe(btn.get("action") or {}),
                            bg=theme.CARD, fg=theme.TEXT_MUTED,
                            font=theme.FONT_SMALL, wraplength=130)
            desc.pack(padx=6, pady=(0, 8))
            status = tk.Label(card, text="ready" if btn.get("enabled", True)
                              else "disabled", bg=theme.CARD,
                              fg=theme.TEXT_MUTED, font=theme.FONT_SMALL)
            status.pack(pady=(0, 8))
            card.bind("<Button-1>",
                      lambda _e, b=btn: self._open_button_editor(b))
            for child in (canvas, name, desc, status):
                child.bind("<Button-1>",
                           lambda _e, b=btn: self._open_button_editor(b))
            self._button_cards[btn["id"]] = (card, canvas, status)

    # -- connection ----------------------------------------------------------

    def _connect(self):
        cfg = self.config_mgr.data
        self._log("Connecting...")
        self.serial_mgr.connect(port=cfg.get("com_port", ""),
                                baud=cfg.get("baud", 115200),
                                auto_reconnect=cfg.get("auto_reconnect",
                                                       True))

    def _toggle_connection(self):
        if self.serial_mgr.connected or \
                (self.serial_mgr._thread is not None
                 and self.serial_mgr._thread.is_alive()):
            self.serial_mgr.disconnect()
            self._set_status_ui("disconnected", "disconnected by user")
        else:
            self._connect()

    def _start_simulator(self):
        self.simulator = FakeArduino()
        port = self.simulator.start()
        self.sim_label.configure(
            text="Demo mode — virtual Arduino on %s" % self.simulator.url)
        self._log("Virtual Arduino started on %s" % self.simulator.url)
        self.serial_mgr.connect(port=self.simulator.url, auto_reconnect=False)

    # -- event loop ----------------------------------------------------------

    def _poll_queue(self):
        for item in self.events.drain():
            if item[0] == "event":
                self._handle_message(item[1])
            else:
                _kind, state, detail = item
                self._set_status_ui(state, detail)
        if self._diag is not None and self._diag.winfo_exists():
            self._refresh_diagnostics()
        self.root.after(50, self._poll_queue)

    def _handle_message(self, msg):
        mtype = msg.get("t")
        if mtype == "hello":
            self.device_label.configure(
                text="ID: %s\nFirmware: %s\nButtons: %s\nPotentiometer: %s"
                     % (msg.get("id"), msg.get("fw"), msg.get("buttons"),
                        "yes" if msg.get("pot") else "no"),
                fg=theme.TEXT)
            self._log("Device identified: %s fw %s (%d buttons)"
                      % (msg.get("id"), msg.get("fw"), msg.get("buttons")))
        elif mtype == "btn":
            number = msg["n"]
            pressed = msg["s"] == 1
            self._flash_button(number, pressed)
            if pressed:
                btn = self.config_mgr.get_button(number)
                if btn is None:
                    return
                if not btn.get("enabled", True):
                    self._log("Button %d pressed (disabled)" % number)
                    return
                ok, text = actions_mod.execute(btn.get("action") or {})
                self._log("Button %d (%s): %s%s"
                          % (number, btn.get("name", "?"), text,
                             "" if ok else " [failed]"))
        elif mtype == "pot":
            self._handle_pot(msg["v"])
        elif mtype == "err":
            self._log("Device error %s: %s" % (msg.get("code"),
                                               msg.get("msg", "")))

    def _handle_pot(self, raw):
        events = self.pot_proc.process(raw)
        mapped = self.pot_proc.current_value
        if mapped is not None:
            self.pot_value_label.configure(text=str(mapped))
            self.pot_fn_label.configure(
                text=self.config_mgr.data.get("pot", {}).get("function",
                                                            "volume"))
            self._draw_pot_bar(mapped)
        for event in events:
            ok, text = actions_mod.execute_pot_event(event)
            self._log("Potentiometer: %s%s"
                      % (text, "" if ok else " [failed]"))

    def _draw_pot_bar(self, mapped):
        pot_cfg = self.config_mgr.data.get("pot", {})
        lo = pot_cfg.get("min", 0)
        hi = pot_cfg.get("max", 100)
        width = self.pot_bar.winfo_width() or 200
        self.pot_bar.delete("all")
        frac = 0.0 if hi == lo else (mapped - lo) / float(hi - lo)
        frac = max(0.0, min(1.0, frac))
        self.pot_bar.create_rectangle(0, 0, width * frac, 14,
                                      fill=theme.ACCENT, outline="")

    def _flash_button(self, number, pressed):
        entry = self._button_cards.get(number)
        if entry is None:
            return
        card, _canvas, status = entry
        if pressed:
            card.configure(bg=theme.CARD_PRESSED)
            status.configure(text="pressed", fg=theme.ACCENT)
            self._pressed.add(number)
        else:
            card.configure(bg=theme.CARD)
            status.configure(text="ready", fg=theme.TEXT_MUTED)
            self._pressed.discard(number)

    def _set_status_ui(self, state, detail=""):
        colors = {"connected": theme.OK, "connecting": theme.WARN,
                  "reconnecting": theme.WARN, "disconnected": theme.TEXT_MUTED,
                  "error": theme.DANGER}
        label = {"connected": "Connected", "connecting": "Connecting...",
                 "reconnecting": "Reconnecting...",
                 "disconnected": "Disconnected", "error": "Error"}.get(
                     state, state)
        self.status_pill.configure(text=label,
                                   fg=colors.get(state, theme.TEXT_MUTED))
        self.connect_btn.configure(
            text="Disconnect" if state == "connected" else "Connect")
        if detail:
            self._log("%s: %s" % (label, detail))
        if state == "disconnected":
            self.device_label.configure(text="Not connected",
                                        fg=theme.TEXT_MUTED)

    # -- activity log ----------------------------------------------------------

    def _log(self, text):
        self._activity_lines.append(text)
        self._activity_lines = self._activity_lines[-ACTIVITY_LIMIT:]
        self.activity.configure(state="normal")
        self.activity.delete("1.0", "end")
        self.activity.insert("end", "\n".join(self._activity_lines))
        self.activity.see("end")
        self.activity.configure(state="disabled")

    # -- dialogs ----------------------------------------------------------

    def _open_button_editor(self, button):
        dialog = dialogs.ButtonEditorDialog(self.root, button)
        result = dialog.show()
        if result is not None:
            self.config_mgr.set_button(result["id"], result)
            self.config_mgr.save()
            self._refresh_button_cards()
            self._log("Button %d configured: %s"
                      % (result["id"],
                         actions_mod.describe(result["action"])))

    def _open_settings(self):
        dialog = dialogs.SettingsDialog(self.root, self.config_mgr,
                                        self.serial_mgr,
                                        on_apply=None)
        changed = dialog.show()
        if changed:
            self.pot_proc.configure(self.config_mgr.data.get("pot", {}))
            self._refresh_button_cards()
            self._apply_startup_setting()
            self._log("Settings saved")
            # Reconnect with the new port/baud if currently connected.
            if self.serial_mgr.connected:
                self._connect()

    def _apply_startup_setting(self):
        enabled = self.config_mgr.data.get("startup_with_windows", False)
        if os.name == "nt":
            win32util.set_startup_with_windows(enabled)

    def _open_diagnostics(self):
        if self._diag is not None and self._diag.winfo_exists():
            self._diag.lift()
            return
        top = tk.Toplevel(self.root)
        top.title("Diagnostics")
        top.configure(bg=theme.CARD)
        top.geometry("560x420")
        self._diag = top
        self._diag_widgets = {}
        tk.Label(top, text="Hardware diagnostics", bg=theme.CARD,
                 fg=theme.TEXT, font=theme.FONT_CARD_TITLE).pack(
                     anchor="w", padx=12, pady=(10, 4))
        info = tk.Text(top, height=12, bg=theme.ENTRY_BG, fg=theme.TEXT,
                       font=theme.FONT_MONO, relief="flat", state="disabled")
        info.pack(fill="both", expand=True, padx=12, pady=4)
        self._diag_widgets["info"] = info
        btn_row = tk.Frame(top, bg=theme.CARD)
        btn_row.pack(fill="x", padx=12, pady=8)
        tk.Button(btn_row, text="Send ping", bg=theme.CARD_HOVER,
                  fg=theme.TEXT, activebackground=theme.ACCENT_DARK,
                  relief="flat", command=self._diag_ping).pack(
                      side="left", padx=(0, 8))
        tk.Button(btn_row, text="Refresh ports", bg=theme.CARD_HOVER,
                  fg=theme.TEXT, activebackground=theme.ACCENT_DARK,
                  relief="flat",
                  command=self._refresh_diagnostics).pack(side="left")
        if self.simulator is not None:
            sim_row = tk.Frame(top, bg=theme.CARD)
            sim_row.pack(fill="x", padx=12, pady=(0, 8))
            tk.Label(sim_row, text="Simulate:", bg=theme.CARD,
                     fg=theme.TEXT_MUTED, font=theme.FONT_SMALL).pack(
                         side="left")
            for n in range(1, 6):
                tk.Button(sim_row, text="Btn %d" % n, bg=theme.CARD_HOVER,
                          fg=theme.TEXT, activebackground=theme.ACCENT_DARK,
                          relief="flat",
                          command=lambda n=n: self.simulator.tap(n)).pack(
                              side="left", padx=3)
            tk.Button(sim_row, text="Pot sweep", bg=theme.CARD_HOVER,
                      fg=theme.TEXT, activebackground=theme.ACCENT_DARK,
                      relief="flat",
                      command=lambda: self.simulator.sweep_pot(0, 1023)
                      ).pack(side="left", padx=3)
        top.protocol("WM_DELETE_WINDOW", self._close_diagnostics)

    def _close_diagnostics(self):
        if self._diag is not None:
            self._diag.destroy()
        self._diag = None
        self._diag_widgets = {}

    def _diag_ping(self):
        if self.serial_mgr.ping():
            self._log("Ping sent, waiting for pong...")
        else:
            self._log("Ping failed: not connected")

    def _refresh_diagnostics(self):
        info = self._diag_widgets.get("info")
        if info is None:
            return
        mgr = self.serial_mgr
        ports = mgr.list_ports()
        lines = [
            "Status: %s" % ("connected" if mgr.connected else "disconnected"),
            "Port: %s" % (mgr.port or "-"),
            "Baud: %d" % mgr.baud,
            "Device: %s" % (mgr.device_info or "-"),
            "Messages received: %d" % mgr.messages_received,
            "Malformed lines ignored: %d" % mgr.malformed_count,
            "Last message: %s"
            % ("%.1fs ago" % (0 if not mgr.last_message_at else
                              __import__("time").time()
                              - mgr.last_message_at)
               if mgr.last_message_at else "-"),
            "",
            "Available ports:",
        ]
        for device, desc in ports:
            lines.append("  %s  %s" % (device, desc))
        if self.simulator is not None:
            lines.append("")
            lines.append("Simulator: %s" % self.simulator.url)
        info.configure(state="normal")
        info.delete("1.0", "end")
        info.insert("end", "\n".join(lines))
        info.configure(state="disabled")

    # -- close ----------------------------------------------------------

    def _on_close(self):
        try:
            self.config_mgr.save()
        except Exception:
            pass
        try:
            self.serial_mgr.disconnect()
        except Exception:
            pass
        if self.simulator is not None:
            try:
                self.simulator.stop()
            except Exception:
                pass
        self.root.destroy()


def run_app(config_dir=None, simulate=False):
    root = tk.Tk()
    try:
        root.iconbitmap(default="")
    except Exception:
        pass
    app = FaresDeckApp(root, config_dir=config_dir, simulate=simulate)
    if not simulate and not app.config_mgr.data.get("auto_connect", True):
        app._log("Auto-connect is off — press Connect when ready.")
    root.mainloop()
