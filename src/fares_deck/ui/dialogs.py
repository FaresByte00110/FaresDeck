"""Fares Deck dialogs — button editor and settings.

Both dialogs are plain Tkinter Toplevels, styled to the dark theme.
The button editor supports:
- name, icon (with live vector preview), enable/disable
- action type: launch app / open file / open folder / hotkey / volume / media
- file/folder/app picker through the native file browser
- hotkey capture: press the key combination while recording

The settings dialog covers: COM port (with refresh + auto-detect note),
baud rate, auto-connect, auto-reconnect, start with Windows, potentiometer
options (function, min/max, sensitivity, dead zone, invert), and
configuration import/export/reset.
"""

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .. import actions as actions_mod
from ..config import ACTION_TYPES, POT_FUNCTIONS
from . import theme

ACTION_LABELS = {
    "none": "No action",
    "launch_app": "Launch application",
    "open_file": "Open file",
    "open_folder": "Open folder",
    "hotkey": "Keyboard shortcut",
    "volume_up": "Volume up",
    "volume_down": "Volume down",
    "volume_mute": "Mute / unmute",
    "media_play_pause": "Play / pause media",
    "media_next": "Next track",
    "media_prev": "Previous track",
}

# Tk keysym -> config key name for hotkey capture.
_KEYSYM_MAP = {
    "Control_L": "ctrl", "Control_R": "ctrl",
    "Alt_L": "alt", "Alt_R": "alt",
    "Shift_L": "shift", "Shift_R": "shift",
    "Super_L": "win", "Super_R": "win",
    "Return": "enter", "Escape": "esc", "space": "space",
    "Tab": "tab", "BackSpace": "backspace", "Delete": "delete",
    "Insert": "insert", "Home": "home", "End": "end",
    "Prior": "pageup", "Next": "pagedown",
    "Up": "up", "Down": "down", "Left": "left", "Right": "right",
    "Caps_Lock": "capslock", "Num_Lock": "numlock",
    "Print": "printscreen", "Pause": "pause",
}


def _style_dialog(root):
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("TLabel", background=theme.CARD, foreground=theme.TEXT,
                    font=theme.FONT_BODY)
    style.configure("TButton", background=theme.CARD_HOVER,
                    foreground=theme.TEXT, font=theme.FONT_BODY,
                    borderwidth=0, padding=6)
    style.map("TButton", background=[("active", theme.ACCENT_DARK)])
    style.configure("TCheckbutton", background=theme.CARD,
                    foreground=theme.TEXT, font=theme.FONT_BODY)
    style.configure("TCombobox", fieldbackground=theme.ENTRY_BG,
                    background=theme.ENTRY_BG, foreground=theme.TEXT)
    style.configure("TEntry", fieldbackground=theme.ENTRY_BG,
                    foreground=theme.TEXT)
    style.configure("TScale", background=theme.CARD, troughcolor=theme.BG)


class ButtonEditorDialog(object):
    """Edit one button's name, icon, action and enabled state."""

    def __init__(self, parent, button):
        self.result = None
        self.button = dict(button)
        self.button["action"] = dict(button.get("action") or {})
        self.top = tk.Toplevel(parent)
        self.top.title("Edit Button %d" % self.button["id"])
        self.top.configure(bg=theme.CARD)
        self.top.resizable(False, False)
        self.top.transient(parent)
        self.top.grab_set()
        self._capturing = False
        self._captured = list(self.button["action"].get("keys") or [])
        self._build()
        self._refresh_action_fields()
        self.top.bind("<KeyPress>", self._on_key_press)
        self.top.bind("<KeyRelease>", self._on_key_release)

    def _build(self):
        t = self.top
        pad = {"padx": 12, "pady": 6}
        tk.Label(t, text="Button %d" % self.button["id"],
                 bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT_CARD_TITLE).grid(
                     row=0, column=0, columnspan=3, sticky="w", **pad)

        tk.Label(t, text="Name", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=1, column=0, sticky="w", **pad)
        self.name_var = tk.StringVar(value=self.button.get("name", ""))
        tk.Entry(t, textvariable=self.name_var, width=32,
                 bg=theme.ENTRY_BG, fg=theme.TEXT,
                 insertbackground=theme.TEXT).grid(
                     row=1, column=1, columnspan=2, sticky="ew", **pad)

        tk.Label(t, text="Icon", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=2, column=0, sticky="w", **pad)
        self.icon_var = tk.StringVar(value=self.button.get("icon", "app"))
        self.icon_combo = ttk.Combobox(
            t, textvariable=self.icon_var, values=list(theme.ICON_KINDS),
            state="readonly", width=14)
        self.icon_combo.grid(row=2, column=1, sticky="w", **pad)
        self.icon_combo.bind("<<ComboboxSelected>>", self._refresh_preview)
        self.preview = tk.Canvas(t, width=48, height=48, bg=theme.BG,
                                 highlightthickness=0)
        self.preview.grid(row=2, column=2, **pad)
        self._refresh_preview()

        tk.Label(t, text="Action", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=3, column=0, sticky="w", **pad)
        self.action_var = tk.StringVar(
            value=self.button["action"].get("type", "none"))
        self.action_combo = ttk.Combobox(
            t, textvariable=self.action_var,
            values=[ACTION_LABELS[a] for a in ACTION_TYPES],
            state="readonly", width=28)
        self.action_combo.grid(row=3, column=1, columnspan=2, sticky="ew",
                               **pad)
        self.action_combo.bind("<<ComboboxSelected>>",
                               lambda _e: self._refresh_action_fields())

        # Path row (launch/open).
        self.path_label = tk.Label(t, text="Path", bg=theme.CARD,
                                   fg=theme.TEXT_MUTED, font=theme.FONT_BODY)
        self.path_var = tk.StringVar(
            value=self.button["action"].get("path", ""))
        self.path_entry = tk.Entry(t, textvariable=self.path_var, width=32,
                                   bg=theme.ENTRY_BG, fg=theme.TEXT,
                                   insertbackground=theme.TEXT)
        self.path_btn = tk.Button(t, text="Browse...",
                                  bg=theme.CARD_HOVER, fg=theme.TEXT,
                                  activebackground=theme.ACCENT_DARK,
                                  relief="flat", command=self._browse)

        # Hotkey row.
        self.keys_label = tk.Label(t, text="Shortcut", bg=theme.CARD,
                                   fg=theme.TEXT_MUTED, font=theme.FONT_BODY)
        self.keys_var = tk.StringVar(
            value="+".join(self._captured))
        self.keys_entry = tk.Entry(t, textvariable=self.keys_var, width=20,
                                   bg=theme.ENTRY_BG, fg=theme.TEXT,
                                   state="readonly")
        self.capture_btn = tk.Button(t, text="Record keys",
                                     bg=theme.CARD_HOVER, fg=theme.TEXT,
                                     activebackground=theme.ACCENT_DARK,
                                     relief="flat",
                                     command=self._toggle_capture)

        self.enabled_var = tk.BooleanVar(value=self.button.get("enabled", True))
        tk.Checkbutton(t, text="Enabled", variable=self.enabled_var,
                       bg=theme.CARD, fg=theme.TEXT,
                       activebackground=theme.CARD,
                       selectcolor=theme.CARD).grid(
                           row=6, column=0, columnspan=3, sticky="w", **pad)

        btn_row = tk.Frame(t, bg=theme.CARD)
        btn_row.grid(row=7, column=0, columnspan=3, pady=12)
        tk.Button(btn_row, text="Save", width=12, bg=theme.ACCENT,
                  fg="white", activebackground=theme.ACCENT_DARK,
                  relief="flat", command=self._save).pack(side="left", padx=6)
        tk.Button(btn_row, text="Cancel", width=12, bg=theme.CARD_HOVER,
                  fg=theme.TEXT, activebackground=theme.ACCENT_DARK,
                  relief="flat", command=self.top.destroy).pack(side="left",
                                                                 padx=6)

    def _refresh_preview(self, _event=None):
        self.preview.delete("all")
        theme.draw_icon(self.preview, self.icon_var.get(), 24, 24, 30,
                        theme.ACCENT)

    def _action_type(self):
        label = self.action_var.get()
        for key, value in ACTION_LABELS.items():
            if value == label:
                return key
        return "none"

    def _refresh_action_fields(self):
        atype = self._action_type()
        for widget in (self.path_label, self.path_entry, self.path_btn,
                       self.keys_label, self.keys_entry, self.capture_btn):
            widget.grid_remove()
        if atype in ("launch_app", "open_file", "open_folder"):
            self.path_label.grid(row=4, column=0, sticky="w", padx=12, pady=6)
            self.path_entry.grid(row=4, column=1, sticky="ew", padx=12, pady=6)
            self.path_btn.grid(row=4, column=2, padx=12, pady=6)
        elif atype == "hotkey":
            self.keys_label.grid(row=4, column=0, sticky="w", padx=12, pady=6)
            self.keys_entry.grid(row=4, column=1, sticky="ew", padx=12, pady=6)
            self.capture_btn.grid(row=4, column=2, padx=12, pady=6)

    def _browse(self):
        atype = self._action_type()
        if atype == "open_folder":
            path = filedialog.askdirectory(parent=self.top)
        elif atype == "launch_app":
            path = filedialog.askopenfilename(
                parent=self.top, title="Select application",
                filetypes=[("Applications", "*.exe *.bat *.cmd"),
                           ("All files", "*.*")])
        else:
            path = filedialog.askopenfilename(parent=self.top,
                                              title="Select file")
        if path:
            self.path_var.set(path)

    def _toggle_capture(self):
        self._capturing = not self._capturing
        if self._capturing:
            self._captured = []
            self.keys_var.set("press keys now...")
            self.capture_btn.configure(text="Stop")
            self.top.focus_set()
        else:
            self.keys_var.set("+".join(self._captured))
            self.capture_btn.configure(text="Record keys")

    def _on_key_press(self, event):
        if not self._capturing:
            return
        name = _KEYSYM_MAP.get(event.keysym)
        if name is None:
            name = event.keysym.lower() if len(event.keysym) == 1 else None
        if name and name not in self._captured:
            self._captured.append(name)
            self.keys_var.set("+".join(self._captured))

    def _on_key_release(self, _event):
        pass

    def _save(self):
        if self._capturing:
            self._toggle_capture()
        action = {"type": self._action_type(),
                  "path": self.path_var.get().strip(),
                  "keys": list(self._captured)}
        if action["type"] in ("launch_app", "open_file", "open_folder") \
                and not action["path"]:
            messagebox.showwarning("Missing path",
                                   "Please choose a file, folder or "
                                   "application for this action.",
                                   parent=self.top)
            return
        if action["type"] == "hotkey" and not action["keys"]:
            messagebox.showwarning("Missing shortcut",
                                   "Please record a keyboard shortcut.",
                                   parent=self.top)
            return
        self.result = {
            "id": self.button["id"],
            "name": self.name_var.get().strip() or
                    "Button %d" % self.button["id"],
            "icon": self.icon_var.get(),
            "enabled": bool(self.enabled_var.get()),
            "action": action,
        }
        self.top.destroy()

    def show(self):
        self.top.wait_window()
        return self.result


class SettingsDialog(object):
    """Application settings: connection, potentiometer, startup, config."""

    def __init__(self, parent, config_mgr, serial_mgr, on_apply):
        self.config = config_mgr
        self.serial_mgr = serial_mgr
        self.on_apply = on_apply
        self.result = False
        self.top = tk.Toplevel(parent)
        self.top.title("Settings")
        self.top.configure(bg=theme.CARD)
        self.top.resizable(False, False)
        self.top.transient(parent)
        self.top.grab_set()
        self._build()

    def _build(self):
        t = self.top
        cfg = self.config.data
        pad = {"padx": 12, "pady": 5}
        row = 0

        tk.Label(t, text="Connection", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT_CARD_TITLE).grid(
                     row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        tk.Label(t, text="COM port", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        ports = [d for d, _ in self.serial_mgr.list_ports()]
        self.port_var = tk.StringVar(
            value=cfg.get("com_port") or "Auto-detect")
        values = ["Auto-detect"] + ports
        if cfg.get("com_port") and cfg["com_port"] not in values:
            values.append(cfg["com_port"])
        self.port_combo = ttk.Combobox(t, textvariable=self.port_var,
                                       values=values, state="readonly",
                                       width=26)
        self.port_combo.grid(row=row, column=1, columnspan=2, sticky="ew",
                             **pad)
        row += 1
        tk.Label(t, text="Baud rate", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        self.baud_var = tk.IntVar(value=cfg.get("baud", 115200))
        ttk.Combobox(t, textvariable=self.baud_var,
                     values=[9600, 57600, 115200], state="readonly",
                     width=10).grid(row=row, column=1, sticky="w", **pad)
        row += 1
        self.autoconnect_var = tk.BooleanVar(value=cfg.get("auto_connect",
                                                           True))
        tk.Checkbutton(t, text="Connect automatically on startup",
                       variable=self.autoconnect_var, bg=theme.CARD,
                       fg=theme.TEXT, activebackground=theme.CARD,
                       selectcolor=theme.CARD).grid(
                           row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        self.autoreconnect_var = tk.BooleanVar(
            value=cfg.get("auto_reconnect", True))
        tk.Checkbutton(t, text="Reconnect automatically if unplugged",
                       variable=self.autoreconnect_var, bg=theme.CARD,
                       fg=theme.TEXT, activebackground=theme.CARD,
                       selectcolor=theme.CARD).grid(
                           row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        self.startup_var = tk.BooleanVar(
            value=cfg.get("startup_with_windows", False))
        tk.Checkbutton(t, text="Start with Windows",
                       variable=self.startup_var, bg=theme.CARD,
                       fg=theme.TEXT, activebackground=theme.CARD,
                       selectcolor=theme.CARD).grid(
                           row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1

        tk.Label(t, text="Potentiometer", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT_CARD_TITLE).grid(
                     row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        pot = cfg.get("pot", {})
        tk.Label(t, text="Function", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        self.pot_fn_var = tk.StringVar(value=pot.get("function", "volume"))
        ttk.Combobox(t, textvariable=self.pot_fn_var,
                     values=list(POT_FUNCTIONS), state="readonly",
                     width=12).grid(row=row, column=1, sticky="w", **pad)
        row += 1
        tk.Label(t, text="Range", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        range_frame = tk.Frame(t, bg=theme.CARD)
        range_frame.grid(row=row, column=1, columnspan=2, sticky="w", **pad)
        self.pot_min_var = tk.IntVar(value=pot.get("min", 0))
        self.pot_max_var = tk.IntVar(value=pot.get("max", 100))
        tk.Spinbox(range_frame, from_=0, to=1000, width=6,
                   textvariable=self.pot_min_var, bg=theme.ENTRY_BG,
                   fg=theme.TEXT, buttonbackground=theme.CARD_HOVER).pack(
                       side="left")
        tk.Label(range_frame, text=" to ", bg=theme.CARD,
                 fg=theme.TEXT_MUTED).pack(side="left")
        tk.Spinbox(range_frame, from_=0, to=1000, width=6,
                   textvariable=self.pot_max_var, bg=theme.ENTRY_BG,
                   fg=theme.TEXT, buttonbackground=theme.CARD_HOVER).pack(
                       side="left")
        row += 1
        tk.Label(t, text="Sensitivity", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        self.sens_var = tk.IntVar(value=pot.get("sensitivity", 1))
        tk.Scale(t, from_=1, to=10, orient="horizontal",
                 variable=self.sens_var, bg=theme.CARD, fg=theme.TEXT,
                 highlightthickness=0, length=160).grid(
                     row=row, column=1, columnspan=2, sticky="w", **pad)
        row += 1
        tk.Label(t, text="Dead zone", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        self.dz_var = tk.IntVar(value=pot.get("dead_zone", 2))
        tk.Scale(t, from_=0, to=32, orient="horizontal",
                 variable=self.dz_var, bg=theme.CARD, fg=theme.TEXT,
                 highlightthickness=0, length=160).grid(
                     row=row, column=1, columnspan=2, sticky="w", **pad)
        row += 1
        self.invert_var = tk.BooleanVar(value=pot.get("invert", False))
        tk.Checkbutton(t, text="Invert direction",
                       variable=self.invert_var, bg=theme.CARD,
                       fg=theme.TEXT, activebackground=theme.CARD,
                       selectcolor=theme.CARD).grid(
                           row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1

        tk.Label(t, text="Configuration", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT_CARD_TITLE).grid(
                     row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        cfg_row = tk.Frame(t, bg=theme.CARD)
        cfg_row.grid(row=row, column=0, columnspan=3, pady=4)
        for label, cmd in (("Import...", self._import),
                           ("Export...", self._export),
                           ("Reset", self._reset)):
            tk.Button(cfg_row, text=label, bg=theme.CARD_HOVER,
                      fg=theme.TEXT, activebackground=theme.ACCENT_DARK,
                      relief="flat", command=cmd).pack(side="left", padx=4)
        row += 1

        btn_row = tk.Frame(t, bg=theme.CARD)
        btn_row.grid(row=row, column=0, columnspan=3, pady=12)
        tk.Button(btn_row, text="Save", width=12, bg=theme.ACCENT,
                  fg="white", activebackground=theme.ACCENT_DARK,
                  relief="flat", command=self._save).pack(side="left", padx=6)
        tk.Button(btn_row, text="Cancel", width=12, bg=theme.CARD_HOVER,
                  fg=theme.TEXT, activebackground=theme.ACCENT_DARK,
                  relief="flat", command=self.top.destroy).pack(side="left",
                                                                 padx=6)

    def _import(self):
        path = filedialog.askopenfilename(
            parent=self.top, title="Import configuration",
            filetypes=[("JSON", "*.json"), ("All files", "*.*")])
        if path and self.config.import_from(path):
            messagebox.showinfo("Imported",
                                "Configuration imported.", parent=self.top)
            self.result = True
            self.top.destroy()
        elif path:
            messagebox.showerror("Import failed", self.config.last_error,
                                 parent=self.top)

    def _export(self):
        path = filedialog.asksaveasfilename(
            parent=self.top, title="Export configuration",
            defaultextension=".json",
            filetypes=[("JSON", "*.json"), ("All files", "*.*")])
        if path:
            if self.config.export_to(path):
                messagebox.showinfo("Exported",
                                    "Configuration exported to:\n%s" % path,
                                    parent=self.top)
            else:
                messagebox.showerror("Export failed", self.config.last_error,
                                     parent=self.top)

    def _reset(self):
        if messagebox.askyesno("Reset settings",
                               "Reset all settings and buttons to defaults?",
                               parent=self.top):
            self.config.reset()
            self.result = True
            self.top.destroy()

    def _save(self):
        port = self.port_var.get()
        self.config.data["com_port"] = "" if port == "Auto-detect" else port
        self.config.data["baud"] = int(self.baud_var.get())
        self.config.data["auto_connect"] = bool(self.autoconnect_var.get())
        self.config.data["auto_reconnect"] = bool(
            self.autoreconnect_var.get())
        self.config.data["startup_with_windows"] = bool(self.startup_var.get())
        self.config.data["pot"] = {
            "function": self.pot_fn_var.get(),
            "min": int(self.pot_min_var.get()),
            "max": int(self.pot_max_var.get()),
            "sensitivity": int(self.sens_var.get()),
            "dead_zone": int(self.dz_var.get()),
            "invert": bool(self.invert_var.get()),
        }
        if self.config.save():
            self.result = True
            self.top.destroy()
        else:
            messagebox.showerror("Save failed", self.config.last_error,
                                 parent=self.top)

    def show(self):
        self.top.wait_window()
        return self.result
