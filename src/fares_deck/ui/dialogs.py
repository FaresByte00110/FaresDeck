"""Fares Deck dialogs — button editor and settings.

Both dialogs are plain Tkinter Toplevels, styled to the active theme
(theme.set_palette() rebinds the theme module's color globals, so dialogs
constructed after a palette change pick it up automatically).

The button editor supports:
- name, icon (with live vector preview), color (accent default, presets,
  or a custom hex), enable/disable
- action type: launch app / open file / open folder / hotkey / volume /
  media / open URL / lock PC / type text / screenshot / switch profile
- file/folder/app picker through the native file browser
- hotkey capture: press the key combination while recording
- a second, identical long-press action (fired when the button is held)

The settings dialog covers: COM port (with refresh + auto-detect note),
baud rate, auto-connect, auto-reconnect, start with Windows, appearance
(theme, accent, panels, columns, always on top), behavior (sound on
press, tray, long-press timing), potentiometer options (function, range,
sensitivity, dead zone, invert, step), profiles, and configuration
import/export/reset.
"""

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from ..config import ACTION_TYPES, POT_FUNCTIONS
from . import theme

ACTION_LABELS = {
    "none": "No action",
    "launch_app": "Launch application",
    "open_file": "Open file",
    "open_folder": "Open folder",
    "hotkey": "Shortcut (keyboard hotkey)",
    "volume_up": "Volume up",
    "volume_down": "Volume down",
    "volume_mute": "Mute / unmute",
    "media_play_pause": "Play / pause media",
    "media_next": "Next track",
    "media_prev": "Previous track",
    "open_url": "Open URL",
    "lock_pc": "Lock computer",
    "type_text": "Type text",
    "screenshot": "Take screenshot",
    "switch_profile": "Switch profile",
}

# One-click shortcut presets shown under the hotkey editor
# (label shown on the button, keys recorded when clicked).
HOTKEY_PRESETS = (
    ("Ctrl+C", ["ctrl", "c"]),
    ("Ctrl+V", ["ctrl", "v"]),
    ("Ctrl+X", ["ctrl", "x"]),
    ("Alt+Tab", ["alt", "tab"]),
    ("Win+D", ["win", "d"]),
    ("Ctrl+Z", ["ctrl", "z"]),
    ("Ctrl+S", ["ctrl", "s"]),
)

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


class _ActionEditor(object):
    """One action block inside the button editor dialog.

    Shows the action-type dropdown plus the fields that type needs:
    a path/URL row (with Browse for files), a hotkey row (with Record
    and one-click presets), or a text row (for type_text). No extra
    fields for the other types.
    """

    def __init__(self, parent, title, action, dialog):
        self.dialog = dialog
        self.action = dict(action or {})
        self.frame = tk.LabelFrame(parent, text=title, bg=theme.CARD,
                                   fg=theme.TEXT_MUTED, font=theme.FONT_SMALL,
                                   padx=8, pady=6)
        self._capturing = False
        self._captured = list(self.action.get("keys") or [])
        self._build()
        self._refresh_fields()

    def _build(self):
        f = self.frame
        tk.Label(f, text="Action", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=0, column=0, sticky="w",
                                            padx=6, pady=4)
        self.action_var = tk.StringVar(
            value=ACTION_LABELS.get(self.action.get("type", "none"),
                                    "No action"))
        self.action_combo = ttk.Combobox(
            f, textvariable=self.action_var,
            values=[ACTION_LABELS[a] for a in ACTION_TYPES],
            state="readonly", width=28)
        self.action_combo.grid(row=0, column=1, columnspan=2, sticky="ew",
                               padx=6, pady=4)
        self.action_combo.bind("<<ComboboxSelected>>",
                               lambda _e: self._refresh_fields())

        # Path / URL row.
        self.path_label = tk.Label(f, text="Path", bg=theme.CARD,
                                   fg=theme.TEXT_MUTED, font=theme.FONT_BODY)
        self.path_var = tk.StringVar(value=self.action.get("path", ""))
        self.path_entry = tk.Entry(f, textvariable=self.path_var, width=30,
                                   bg=theme.ENTRY_BG, fg=theme.TEXT,
                                   insertbackground=theme.TEXT)
        self.path_btn = tk.Button(f, text="Browse...",
                                  bg=theme.CARD_HOVER, fg=theme.TEXT,
                                  activebackground=theme.ACCENT_DARK,
                                  relief="flat", command=self._browse)

        # Hotkey row.
        self.keys_label = tk.Label(f, text="Shortcut", bg=theme.CARD,
                                   fg=theme.TEXT_MUTED, font=theme.FONT_BODY)
        self.keys_var = tk.StringVar(value="+".join(self._captured))
        self.keys_entry = tk.Entry(f, textvariable=self.keys_var, width=20,
                                   bg=theme.ENTRY_BG, fg=theme.TEXT,
                                   state="readonly")
        self.capture_btn = tk.Button(f, text="Record keys",
                                     bg=theme.CARD_HOVER, fg=theme.TEXT,
                                     activebackground=theme.ACCENT_DARK,
                                     relief="flat",
                                     command=self._toggle_capture)

        # Quick presets for common shortcuts (one click, no recording).
        self.preset_frame = tk.Frame(f, bg=theme.CARD)
        tk.Label(self.preset_frame, text="Quick:", bg=theme.CARD,
                 fg=theme.TEXT_MUTED, font=theme.FONT_SMALL).pack(
                     side="left", padx=2)
        for label, keys in HOTKEY_PRESETS:
            tk.Button(self.preset_frame, text=label, bg=theme.CARD_HOVER,
                      fg=theme.TEXT, activebackground=theme.ACCENT_DARK,
                      relief="flat", font=theme.FONT_SMALL,
                      command=lambda k=keys: self._apply_preset(k)).pack(
                          side="left", padx=2)

        # Text row (type_text).
        self.text_label = tk.Label(f, text="Text", bg=theme.CARD,
                                   fg=theme.TEXT_MUTED, font=theme.FONT_BODY)
        self.text_var = tk.StringVar(value=self.action.get("text", ""))
        self.text_entry = tk.Entry(f, textvariable=self.text_var, width=30,
                                   bg=theme.ENTRY_BG, fg=theme.TEXT,
                                   insertbackground=theme.TEXT)

    def _action_type(self):
        label = self.action_var.get()
        for key, value in ACTION_LABELS.items():
            if value == label:
                return key
        return "none"

    def _refresh_fields(self):
        atype = self._action_type()
        for widget in (self.path_label, self.path_entry, self.path_btn,
                       self.keys_label, self.keys_entry, self.capture_btn,
                       self.preset_frame,
                       self.text_label, self.text_entry):
            widget.grid_remove()
        if atype in ("launch_app", "open_file", "open_folder"):
            labels = {"launch_app": "Program", "open_file": "File",
                      "open_folder": "Folder"}
            self.path_label.configure(text=labels[atype])
            self.path_label.grid(row=1, column=0, sticky="w", padx=6, pady=4)
            self.path_entry.grid(row=1, column=1, sticky="ew", padx=6, pady=4)
            self.path_btn.grid(row=1, column=2, padx=6, pady=4)
        elif atype == "open_url":
            self.path_label.configure(text="URL")
            self.path_label.grid(row=1, column=0, sticky="w", padx=6, pady=4)
            self.path_entry.grid(row=1, column=1, columnspan=2, sticky="ew",
                                 padx=6, pady=4)
        elif atype == "hotkey":
            self.keys_label.grid(row=1, column=0, sticky="w", padx=6, pady=4)
            self.keys_entry.grid(row=1, column=1, sticky="ew", padx=6, pady=4)
            self.capture_btn.grid(row=1, column=2, padx=6, pady=4)
            self.preset_frame.grid(row=2, column=0, columnspan=3,
                                   sticky="w", padx=6, pady=2)
        elif atype == "type_text":
            self.text_label.grid(row=1, column=0, sticky="w", padx=6, pady=4)
            self.text_entry.grid(row=1, column=1, columnspan=2, sticky="ew",
                                 padx=6, pady=4)

    def _browse(self):
        atype = self._action_type()
        if atype == "open_folder":
            path = filedialog.askdirectory(parent=self.dialog.top)
        elif atype == "launch_app":
            path = filedialog.askopenfilename(
                parent=self.dialog.top, title="Select program",
                filetypes=[("Programs", "*.exe *.bat *.cmd *.lnk"),
                           ("Shortcuts", "*.lnk"),
                           ("All files", "*.*")])
        else:
            path = filedialog.askopenfilename(parent=self.dialog.top,
                                              title="Select file")
        if path:
            self.path_var.set(path)

    def _toggle_capture(self):
        self._capturing = not self._capturing
        if self._capturing:
            self.dialog.start_capture(self)
        else:
            self.dialog.stop_capture()

    def _apply_preset(self, keys):
        """Apply a one-click shortcut preset (stops any recording)."""
        if self._capturing:
            self.dialog.stop_capture()
        self._captured = list(keys)
        self.keys_var.set("+".join(self._captured))

    def on_key_press(self, keysym):
        """Feed a captured keysym into this editor. Returns True if used."""
        if not self._capturing:
            return False
        name = _KEYSYM_MAP.get(keysym)
        if name is None:
            name = keysym.lower() if len(keysym) == 1 else None
        if name and name not in self._captured:
            self._captured.append(name)
            self.keys_var.set("+".join(self._captured))
        return True

    def stop_capture_ui(self):
        self._capturing = False
        self.keys_var.set("+".join(self._captured))
        self.capture_btn.configure(text="Record keys")

    def start_capture_ui(self):
        self._captured = []
        self.keys_var.set("press keys now...")
        self.capture_btn.configure(text="Stop")

    def validate(self):
        """Return an error message string, or None when the action is OK."""
        atype = self._action_type()
        if atype in ("launch_app", "open_file", "open_folder") \
                and not self.path_var.get().strip():
            return "Please choose a file, folder or application."
        if atype == "open_url" and not self.path_var.get().strip():
            return "Please enter a URL."
        if atype == "hotkey" and not self._captured:
            return "Please record a keyboard shortcut."
        if atype == "type_text" and not self.text_var.get():
            return "Please enter the text to type."
        return None

    def get(self):
        return {"type": self._action_type(),
                "path": self.path_var.get().strip(),
                "keys": list(self._captured),
                "text": self.text_var.get()}


class ButtonEditorDialog(object):
    """Edit one button's name, icon, color, actions and enabled state."""

    def __init__(self, parent, button):
        self.result = None
        self.button = dict(button)
        self.button["action"] = dict(button.get("action") or {})
        self.button["long_press_action"] = dict(
            button.get("long_press_action") or {})
        self.top = tk.Toplevel(parent)
        self.top.title("Edit Button %d" % self.button["id"])
        self.top.configure(bg=theme.CARD)
        self.top.resizable(False, False)
        self.top.transient(parent)
        self.top.grab_set()
        self._capturing_editor = None
        self._build()
        self.top.bind("<KeyPress>", self._on_key_press)

    def _build(self):
        t = self.top
        pad = {"padx": 12, "pady": 5}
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

        # Color: default (appearance accent), presets, or custom hex.
        tk.Label(t, text="Color", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=3, column=0, sticky="w", **pad)
        color_frame = tk.Frame(t, bg=theme.CARD)
        color_frame.grid(row=3, column=1, columnspan=2, sticky="w", **pad)
        self.color_var = tk.StringVar(value=self.button.get("color") or "")
        self._color_buttons = {}
        default_btn = tk.Button(
            color_frame, text="Default", bg=theme.CARD_HOVER, fg=theme.TEXT,
            activebackground=theme.ACCENT_DARK, relief="flat",
            command=lambda: self._set_color(""))
        default_btn.pack(side="left", padx=2)
        self._color_buttons[""] = default_btn
        for name, hex_color in theme.ACCENTS.items():
            btn = tk.Button(color_frame, text=" ", bg=hex_color,
                            activebackground=hex_color, relief="flat",
                            width=2, command=lambda h=hex_color:
                            self._set_color(h))
            btn.pack(side="left", padx=2)
            self._color_buttons[hex_color.lower()] = btn
        self.color_hex_var = tk.StringVar(
            value=self.button.get("color") or "")
        tk.Entry(color_frame, textvariable=self.color_hex_var, width=9,
                 bg=theme.ENTRY_BG, fg=theme.TEXT,
                 insertbackground=theme.TEXT).pack(side="left", padx=4)
        tk.Label(color_frame, text="#RRGGBB", bg=theme.CARD,
                 fg=theme.TEXT_MUTED, font=theme.FONT_SMALL).pack(side="left")
        self._highlight_color_button()

        # Main action + long-press action.
        self.action_editor = _ActionEditor(
            t, "Action (short press)", self.button["action"], self)
        self.action_editor.frame.grid(row=4, column=0, columnspan=3,
                                      sticky="ew", padx=12, pady=6)
        self.long_editor = _ActionEditor(
            t, "Long-press action (hold the button)",
            self.button["long_press_action"], self)
        self.long_editor.frame.grid(row=5, column=0, columnspan=3,
                                    sticky="ew", padx=12, pady=6)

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
        tk.Button(btn_row, text="Delete", width=12, bg=theme.DANGER,
                  fg="white", activebackground=theme.ACCENT_DARK,
                  relief="flat", command=self._delete).pack(side="left",
                                                            padx=6)

    def _delete(self):
        """Ask for confirmation, then report a delete result to the app."""
        if messagebox.askyesno(
                "Delete button",
                "Delete %s (button %d)?\nThis cannot be undone."
                % (self.button.get("name", "Button"),
                   self.button["id"]),
                parent=self.top):
            self.result = {"delete": True, "id": self.button["id"]}
            self.top.destroy()

    def _set_color(self, value):
        self.color_var.set(value)
        self.color_hex_var.set(value)
        self._highlight_color_button()

    def _highlight_color_button(self):
        current = (self.color_var.get() or "").lower()
        for key, btn in self._color_buttons.items():
            try:
                btn.configure(relief="sunken" if key == current
                              else "raised")
            except tk.TclError:
                pass

    def _refresh_preview(self, _event=None):
        self.preview.delete("all")
        theme.draw_icon(self.preview, self.icon_var.get(), 24, 24, 30,
                        theme.ACCENT, bg=theme.BG)

    def start_capture(self, editor):
        if self._capturing_editor is not None \
                and self._capturing_editor is not editor:
            self._capturing_editor.stop_capture_ui()
        self._capturing_editor = editor
        editor.start_capture_ui()
        self.top.focus_set()

    def stop_capture(self):
        if self._capturing_editor is not None:
            self._capturing_editor.stop_capture_ui()
            self._capturing_editor = None

    def _on_key_press(self, event):
        if self._capturing_editor is not None:
            self._capturing_editor.on_key_press(event.keysym)

    def _save(self):
        if self._capturing_editor is not None:
            self.stop_capture()
        error = self.action_editor.validate()
        if error:
            messagebox.showwarning("Missing setting", error, parent=self.top)
            return
        error = self.long_editor.validate()
        if error:
            messagebox.showwarning("Missing long-press setting", error,
                                   parent=self.top)
            return
        color = self.color_hex_var.get().strip()
        if color and not (len(color) == 7 and color.startswith("#")):
            messagebox.showwarning(
                "Invalid color",
                "Custom color must be a #RRGGBB hex value (or empty for "
                "the default accent).", parent=self.top)
            return
        self.result = {
            "id": self.button["id"],
            "name": self.name_var.get().strip() or
                    "Button %d" % self.button["id"],
            "icon": self.icon_var.get(),
            "color": color.lower(),
            "enabled": bool(self.enabled_var.get()),
            "action": self.action_editor.get(),
            "long_press_action": self.long_editor.get(),
        }
        self.top.destroy()

    def show(self):
        self.top.wait_window()
        return self.result


class SettingsDialog(object):
    """Application settings: connection, appearance, behavior, pot,
    profiles, and configuration import/export/reset."""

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

        # -- Appearance ------------------------------------------------
        appearance = cfg.get("appearance", {})
        tk.Label(t, text="Appearance", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT_CARD_TITLE).grid(
                     row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        tk.Label(t, text="Theme", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        self.theme_var = tk.StringVar(value=appearance.get("theme", "dark"))
        ttk.Combobox(t, textvariable=self.theme_var,
                     values=["dark", "light"], state="readonly",
                     width=10).grid(row=row, column=1, sticky="w", **pad)
        row += 1
        tk.Label(t, text="Accent color", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        accent = appearance.get("accent", "green")
        self.accent_var = tk.StringVar(
            value=accent if accent in theme.ACCENTS else "custom")
        self.accent_hex_var = tk.StringVar(
            value="" if accent in theme.ACCENTS
            else theme.resolve_accent(accent))
        accent_frame = tk.Frame(t, bg=theme.CARD)
        accent_frame.grid(row=row, column=1, columnspan=2, sticky="w", **pad)
        ttk.Combobox(accent_frame, textvariable=self.accent_var,
                     values=list(theme.ACCENTS) + ["custom"],
                     state="readonly", width=10).pack(side="left")
        tk.Entry(accent_frame, textvariable=self.accent_hex_var, width=9,
                 bg=theme.ENTRY_BG, fg=theme.TEXT,
                 insertbackground=theme.TEXT).pack(side="left", padx=6)
        tk.Label(accent_frame, text="#RRGGBB", bg=theme.CARD,
                 fg=theme.TEXT_MUTED, font=theme.FONT_SMALL).pack(side="left")
        row += 1
        self.show_activity_var = tk.BooleanVar(
            value=appearance.get("show_activity", True))
        tk.Checkbutton(t, text="Show activity log",
                       variable=self.show_activity_var, bg=theme.CARD,
                       fg=theme.TEXT, activebackground=theme.CARD,
                       selectcolor=theme.CARD).grid(
                           row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        self.show_pot_var = tk.BooleanVar(
            value=appearance.get("show_pot", True))
        tk.Checkbutton(t, text="Show potentiometer panel",
                       variable=self.show_pot_var, bg=theme.CARD,
                       fg=theme.TEXT, activebackground=theme.CARD,
                       selectcolor=theme.CARD).grid(
                           row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        self.always_on_top_var = tk.BooleanVar(
            value=appearance.get("always_on_top", False))
        tk.Checkbutton(t, text="Always on top",
                       variable=self.always_on_top_var, bg=theme.CARD,
                       fg=theme.TEXT, activebackground=theme.CARD,
                       selectcolor=theme.CARD).grid(
                           row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        self.hide_disabled_var = tk.BooleanVar(
            value=appearance.get("hide_disabled", True))
        tk.Checkbutton(t, text="Hide disabled buttons",
                       variable=self.hide_disabled_var, bg=theme.CARD,
                       fg=theme.TEXT, activebackground=theme.CARD,
                       selectcolor=theme.CARD).grid(
                           row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        tk.Label(t, text="Button columns", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        self.columns_var = tk.IntVar(value=appearance.get("columns", 5))
        tk.Spinbox(t, from_=3, to=6, width=5,
                   textvariable=self.columns_var, bg=theme.ENTRY_BG,
                   fg=theme.TEXT, buttonbackground=theme.CARD_HOVER).grid(
                       row=row, column=1, sticky="w", **pad)
        row += 1

        # -- Behavior --------------------------------------------------
        behavior = cfg.get("behavior", {})
        tk.Label(t, text="Behavior", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT_CARD_TITLE).grid(
                     row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        self.sound_var = tk.BooleanVar(
            value=behavior.get("sound_on_press", False))
        tk.Checkbutton(t, text="Play a sound on button press",
                       variable=self.sound_var, bg=theme.CARD,
                       fg=theme.TEXT, activebackground=theme.CARD,
                       selectcolor=theme.CARD).grid(
                           row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        self.min_tray_var = tk.BooleanVar(
            value=behavior.get("minimize_to_tray", False))
        tk.Checkbutton(t, text="Minimize to system tray",
                       variable=self.min_tray_var, bg=theme.CARD,
                       fg=theme.TEXT, activebackground=theme.CARD,
                       selectcolor=theme.CARD).grid(
                           row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        self.close_tray_var = tk.BooleanVar(
            value=behavior.get("close_to_tray", False))
        tk.Checkbutton(t, text="Close to system tray (instead of quitting)",
                       variable=self.close_tray_var, bg=theme.CARD,
                       fg=theme.TEXT, activebackground=theme.CARD,
                       selectcolor=theme.CARD).grid(
                           row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        tk.Label(t, text="Long-press time (ms)", bg=theme.CARD,
                 fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        self.long_ms_var = tk.IntVar(value=behavior.get("long_press_ms",
                                                        600))
        tk.Spinbox(t, from_=200, to=3000, increment=100, width=6,
                   textvariable=self.long_ms_var, bg=theme.ENTRY_BG,
                   fg=theme.TEXT, buttonbackground=theme.CARD_HOVER).grid(
                       row=row, column=1, sticky="w", **pad)
        row += 1

        # -- Potentiometer ----------------------------------------------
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
        tk.Label(t, text="Step", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        self.pot_step_var = tk.IntVar(value=pot.get("step", 1))
        tk.Spinbox(t, from_=1, to=20, width=5,
                   textvariable=self.pot_step_var, bg=theme.ENTRY_BG,
                   fg=theme.TEXT, buttonbackground=theme.CARD_HOVER).grid(
                       row=row, column=1, sticky="w", **pad)
        tk.Label(t, text="volume keys / scroll notches per step",
                 bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_SMALL).grid(row=row, column=2, sticky="w",
                                             **pad)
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

        # -- Profiles ----------------------------------------------------
        tk.Label(t, text="Profiles", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.FONT_CARD_TITLE).grid(
                     row=row, column=0, columnspan=3, sticky="w", **pad)
        row += 1
        tk.Label(t, text="Active profile", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        tk.Label(t, text=cfg.get("profile", "Default"), bg=theme.CARD,
                 fg=theme.TEXT, font=theme.FONT_BODY).grid(
                     row=row, column=1, sticky="w", **pad)
        row += 1
        tk.Label(t, text="Save current settings as", bg=theme.CARD,
                 fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        self.profile_name_var = tk.StringVar()
        tk.Entry(t, textvariable=self.profile_name_var, width=20,
                 bg=theme.ENTRY_BG, fg=theme.TEXT,
                 insertbackground=theme.TEXT).grid(
                     row=row, column=1, sticky="w", **pad)
        tk.Button(t, text="Save profile", bg=theme.CARD_HOVER, fg=theme.TEXT,
                  activebackground=theme.ACCENT_DARK, relief="flat",
                  command=self._save_profile).grid(row=row, column=2,
                                                   padx=6, **pad)
        row += 1
        tk.Label(t, text="Manage profile", bg=theme.CARD, fg=theme.TEXT_MUTED,
                 font=theme.FONT_BODY).grid(row=row, column=0, sticky="w",
                                            **pad)
        self.manage_var = tk.StringVar()
        self.manage_combo = ttk.Combobox(
            t, textvariable=self.manage_var,
            values=[p for p in self.config.list_profiles()
                    if p != "Default"],
            state="readonly", width=18)
        self.manage_combo.grid(row=row, column=1, sticky="w", **pad)
        manage_row = tk.Frame(t, bg=theme.CARD)
        manage_row.grid(row=row, column=2, **pad)
        tk.Button(manage_row, text="Rename", bg=theme.CARD_HOVER,
                  fg=theme.TEXT, activebackground=theme.ACCENT_DARK,
                  relief="flat", command=self._rename_profile).pack(
                      side="left", padx=2)
        tk.Button(manage_row, text="Delete", bg=theme.CARD_HOVER,
                  fg=theme.TEXT, activebackground=theme.ACCENT_DARK,
                  relief="flat", command=self._delete_profile).pack(
                      side="left", padx=2)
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

    def _refresh_manage_combo(self):
        self.manage_combo.configure(
            values=[p for p in self.config.list_profiles()
                    if p != "Default"])
        self.manage_var.set("")

    def _save_profile(self):
        name = self.profile_name_var.get().strip()
        if not name:
            messagebox.showwarning("Profile", "Enter a name for the "
                                   "profile first.", parent=self.top)
            return
        # Save the pending settings first so the profile holds them, and
        # persist the active config too so Cancel cannot lose them.
        self._apply_to_config()
        if not self.config.save():
            messagebox.showerror("Profile", self.config.last_error,
                                 parent=self.top)
            return
        if self.config.save_profile(name):
            self._refresh_manage_combo()
            self.profile_name_var.set("")
            self.result = True
            messagebox.showinfo("Profile",
                                "Profile '%s' saved." % name,
                                parent=self.top)
        else:
            messagebox.showerror("Profile", self.config.last_error,
                                 parent=self.top)

    def _rename_profile(self):
        old = self.manage_var.get()
        if not old:
            messagebox.showwarning("Profile", "Pick a profile to rename "
                                   "first.", parent=self.top)
            return
        new = simpledialog.askstring("Rename profile",
                                     "New name for '%s':" % old,
                                     parent=self.top)
        if not new:
            return
        if self.config.rename_profile(old, new.strip()):
            self._refresh_manage_combo()
            self.result = True
            messagebox.showinfo("Profile",
                                "Profile renamed to '%s'." % new.strip(),
                                parent=self.top)
        else:
            messagebox.showerror("Profile", self.config.last_error,
                                 parent=self.top)

    def _delete_profile(self):
        name = self.manage_var.get()
        if not name:
            messagebox.showwarning("Profile", "Pick a profile to delete "
                                   "first.", parent=self.top)
            return
        if not messagebox.askyesno("Delete profile",
                                   "Delete profile '%s'?" % name,
                                   parent=self.top):
            return
        if self.config.delete_profile(name):
            self._refresh_manage_combo()
            self.result = True
            messagebox.showinfo("Profile",
                                "Profile '%s' deleted." % name,
                                parent=self.top)
        else:
            messagebox.showerror("Profile", self.config.last_error,
                                 parent=self.top)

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

    def _apply_to_config(self):
        """Write the dialog's fields into config.data (no save)."""
        port = self.port_var.get()
        self.config.data["com_port"] = "" if port == "Auto-detect" else port
        self.config.data["baud"] = int(self.baud_var.get())
        self.config.data["auto_connect"] = bool(self.autoconnect_var.get())
        self.config.data["auto_reconnect"] = bool(
            self.autoreconnect_var.get())
        self.config.data["startup_with_windows"] = bool(self.startup_var.get())
        accent = self.accent_var.get()
        if accent == "custom":
            accent = self.accent_hex_var.get().strip()
        self.config.data["appearance"] = {
            "theme": self.theme_var.get(),
            "accent": accent,
            "show_activity": bool(self.show_activity_var.get()),
            "show_pot": bool(self.show_pot_var.get()),
            "always_on_top": bool(self.always_on_top_var.get()),
            "columns": int(self.columns_var.get()),
            "hide_disabled": bool(self.hide_disabled_var.get()),
        }
        self.config.data["behavior"] = {
            "sound_on_press": bool(self.sound_var.get()),
            "minimize_to_tray": bool(self.min_tray_var.get()),
            "close_to_tray": bool(self.close_tray_var.get()),
            "long_press_ms": int(self.long_ms_var.get()),
        }
        self.config.data["pot"] = {
            "function": self.pot_fn_var.get(),
            "min": int(self.pot_min_var.get()),
            "max": int(self.pot_max_var.get()),
            "sensitivity": int(self.sens_var.get()),
            "dead_zone": int(self.dz_var.get()),
            "invert": bool(self.invert_var.get()),
            "step": int(self.pot_step_var.get()),
        }

    def _save(self):
        self._apply_to_config()
        if self.config.save():
            self.result = True
            self.top.destroy()
        else:
            messagebox.showerror("Save failed", self.config.last_error,
                                 parent=self.top)

    def show(self):
        self.top.wait_window()
        return self.result
