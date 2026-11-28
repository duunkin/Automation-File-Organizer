from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Any, Callable

# Ensure local imports work whether launched from repo root or src/
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from config import PID_PATH, PROJECT_ROOT, load_config, save_config
from organizer import organize_downloads

TASK_NAME = "DownloadsFileOrganizer"

# Precision Instrument Design Tokens (Warm Mineral Paper + Signal Orange)
PALETTE = {
    "canvas": "#F4F3EF",
    "well": "#EAE8E1",
    "surface": "#FAF9F6",
    "input_bg": "#F4F3EF",
    "input_focus": "#FFFFFF",
    "ink_primary": "#161615",
    "ink_secondary": "#5C5A54",
    "ink_muted": "#8A877F",
    "border": "#DDDAD2",
    "border_strong": "#BDB9AE",
    "accent": "#E54D2E",
    "accent_hover": "#CC4125",
    "dark_btn": "#161615",
    "dark_btn_hover": "#2D2D2B",
    "live": "#2A6F4E",
    "live_bg": "#E3EFE8",
    "danger_bg": "#FCECE8",
}


def enable_high_dpi() -> None:
    if os.name == "nt":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def pick_fonts() -> dict[str, tuple[str, int, str] | tuple[str, int]]:
    if sys.platform == "win32":
        sans = "Segoe UI"
        mono = "Consolas"
    elif sys.platform == "darwin":
        sans = "Helvetica Neue"
        mono = "Menlo"
    else:
        sans = "DejaVu Sans"
        mono = "DejaVu Sans Mono"

    return {
        "title": (sans, 16, "bold"),
        "h2": (sans, 11, "bold"),
        "body": (sans, 9),
        "body_bold": (sans, 9, "bold"),
        "small": (sans, 8),
        "tech": (mono, 8, "bold"),
        "mono": (mono, 9),
        "mono_small": (mono, 8),
    }


# ---------------------------------------------------------------------------
# System Automation Helpers (Background Daemon & Windows Task Scheduler)
# ---------------------------------------------------------------------------

def get_pythonw_executable() -> str:
    py_path = Path(sys.executable)
    pythonw = py_path.with_name("pythonw.exe")
    return str(pythonw if pythonw.exists() else py_path)


def is_pid_running(pid: int) -> bool:
    if os.name == "nt":
        result = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return f'"{pid}"' in result.stdout
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def get_background_status() -> dict[str, Any]:
    if not PID_PATH.exists():
        return {"running": False, "pid": None}
    try:
        pid = int(PID_PATH.read_text(encoding="utf-8").strip())
        if is_pid_running(pid):
            return {"running": True, "pid": pid}
    except (OSError, ValueError):
        pass
    PID_PATH.unlink(missing_ok=True)
    return {"running": False, "pid": None}


def start_background_watcher() -> dict[str, Any]:
    status = get_background_status()
    if status["running"]:
        return status

    exe = get_pythonw_executable()
    script = str(PROJECT_ROOT / "src" / "organizer.py")
    creationflags = 0
    if os.name == "nt":
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS

    proc = subprocess.Popen(
        [exe, script, "--watch", "--apply"],
        cwd=str(PROJECT_ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
    )
    PID_PATH.write_text(str(proc.pid), encoding="utf-8")
    return {"running": True, "pid": proc.pid}


def stop_background_watcher() -> dict[str, Any]:
    status = get_background_status()
    pid = status.get("pid")
    if pid:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/F"],
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        else:
            try:
                os.kill(int(pid), 15)
            except OSError:
                pass
    PID_PATH.unlink(missing_ok=True)
    return {"running": False, "pid": None}


def get_startup_status() -> bool:
    if os.name != "nt":
        return False
    res = subprocess.run(
        ["schtasks", "/Query", "/TN", TASK_NAME],
        capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return res.returncode == 0


def set_startup_enabled(enable: bool) -> tuple[bool, str | None]:
    if os.name != "nt":
        return False, "Auto-startup toggle is configured for Windows Task Scheduler."

    if enable:
        exe = get_pythonw_executable()
        script = str(PROJECT_ROOT / "src" / "organizer.py")
        ps_cmd = (
            f'$action = New-ScheduledTaskAction -Execute "{exe}" '
            f'-Argument \'"{script}" --watch --apply\' '
            f'-WorkingDirectory "{PROJECT_ROOT}"; '
            f'$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME; '
            f'Register-ScheduledTask -TaskName "{TASK_NAME}" -Action $action '
            f'-Trigger $trigger -Description "Automatically organizes files in the background" -Force'
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if res.returncode != 0:
            return get_startup_status(), res.stderr.strip() or "Failed to register task."
    else:
        subprocess.run(
            ["schtasks", "/Delete", "/TN", TASK_NAME, "/F"],
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

    return get_startup_status(), None


# ---------------------------------------------------------------------------
# Custom High-Craft Tkinter Widgets
# ---------------------------------------------------------------------------

class PillSwitch(tk.Canvas):
    """Tactile pill-shaped toggle switch drawn on Canvas."""

    def __init__(
        self,
        parent: tk.Widget,
        initial: bool = False,
        command: Callable[[bool], None] | None = None,
        bg: str = PALETTE["surface"],
    ) -> None:
        super().__init__(
            parent,
            width=46,
            height=26,
            bg=bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._checked = initial
        self._command = command
        self.bind("<Button-1>", self._on_click)
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        track_fill = PALETTE["live"] if self._checked else PALETTE["well"]
        track_outline = PALETTE["live"] if self._checked else PALETTE["border_strong"]

        # Pill track (left cap, center rect, right cap)
        self.create_oval(2, 2, 24, 24, fill=track_fill, outline=track_outline, width=1)
        self.create_oval(22, 2, 44, 24, fill=track_fill, outline=track_outline, width=1)
        self.create_rectangle(13, 2, 33, 24, fill=track_fill, outline="")
        self.create_line(13, 2, 33, 2, fill=track_outline)
        self.create_line(13, 24, 33, 24, fill=track_outline)

        # Thumb
        knob_x = 24 if self._checked else 4
        self.create_oval(
            knob_x,
            4,
            knob_x + 18,
            22,
            fill=PALETTE["surface"],
            outline=PALETTE["border"] if not self._checked else PALETTE["live"],
            width=1,
        )

    def _on_click(self, _event: tk.Event[Any]) -> None:
        self._checked = not self._checked
        self._draw()
        if self._command:
            self._command(self._checked)

    def set(self, value: bool) -> None:
        self._checked = bool(value)
        self._draw()

    def get(self) -> bool:
        return self._checked


class FlatButton(tk.Label):
    """Crisp flat button with hover and tactile press feedback."""

    VARIANTS = {
        "secondary": (PALETTE["surface"], PALETTE["well"], PALETTE["ink_primary"], PALETTE["border"]),
        "primary": (PALETTE["accent"], PALETTE["accent_hover"], "#FAF9F6", PALETTE["accent"]),
        "dark": (PALETTE["dark_btn"], PALETTE["dark_btn_hover"], "#FAF9F6", PALETTE["dark_btn"]),
        "ghost": (PALETTE["surface"], PALETTE["danger_bg"], PALETTE["ink_secondary"], PALETTE["surface"]),
    }

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        command: Callable[[], None],
        variant: str = "secondary",
        font: Any = None,
        padx: int = 12,
        pady: int = 6,
        **kwargs: Any,
    ) -> None:
        bg, hover_bg, fg, border = self.VARIANTS[variant]
        self._bg = bg
        self._hover_bg = hover_bg
        self._fg = fg
        self._hover_fg = PALETTE["accent"] if variant == "ghost" else fg
        self._command = command

        super().__init__(
            parent,
            text=text,
            font=font,
            bg=bg,
            fg=fg,
            padx=padx,
            pady=pady,
            cursor="hand2",
            highlightthickness=1,
            highlightbackground=border,
            highlightcolor=border,
            **kwargs,
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _on_enter(self, _event: tk.Event[Any]) -> None:
        self.configure(bg=self._hover_bg, fg=self._hover_fg)

    def _on_leave(self, _event: tk.Event[Any]) -> None:
        self.configure(bg=self._bg, fg=self._fg)

    def _on_click(self, _event: tk.Event[Any]) -> None:
        self._command()


class StyledEntry(tk.Frame):
    """1px hairline-bordered entry that highlights on focus."""

    def __init__(
        self,
        parent: tk.Widget,
        font: Any,
        textvariable: tk.StringVar | None = None,
        width: int | None = None,
    ) -> None:
        super().__init__(
            parent,
            bg=PALETTE["input_bg"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            highlightcolor=PALETTE["ink_primary"],
        )
        entry_kwargs: dict[str, Any] = {
            "font": font,
            "bg": PALETTE["input_bg"],
            "fg": PALETTE["ink_primary"],
            "insertbackground": PALETTE["ink_primary"],
            "relief": "flat",
            "bd": 0,
        }
        if textvariable is not None:
            entry_kwargs["textvariable"] = textvariable
        if width is not None:
            entry_kwargs["width"] = width

        self.entry = tk.Entry(self, **entry_kwargs)
        self.entry.pack(fill="both", expand=True, padx=8, pady=6)
        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<FocusOut>", self._on_focus_out)

    def _on_focus_in(self, _event: tk.Event[Any]) -> None:
        self.configure(bg=PALETTE["input_focus"], highlightbackground=PALETTE["ink_primary"])
        self.entry.configure(bg=PALETTE["input_focus"])

    def _on_focus_out(self, _event: tk.Event[Any]) -> None:
        self.configure(bg=PALETTE["input_bg"], highlightbackground=PALETTE["border"])
        self.entry.configure(bg=PALETTE["input_bg"])

    def get(self) -> str:
        return self.entry.get()

    def set(self, value: str) -> None:
        self.entry.delete(0, tk.END)
        self.entry.insert(0, value)


# ---------------------------------------------------------------------------
# Main Desktop Application
# ---------------------------------------------------------------------------

class FolioApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.fonts = pick_fonts()
        self.config: dict[str, Any] = load_config()
        self.rule_rows: list[dict[str, Any]] = []
        self._toast_after_id: str | None = None

        self._configure_window()
        self._configure_ttk()
        self._build_layout()
        self._populate_from_config()
        self._refresh_daemon_status()
        self._schedule_status_poll()

    def _configure_window(self) -> None:
        self.root.title("Folio — Automated File Organizer")
        self.root.geometry("1180x760")
        self.root.minsize(980, 640)
        self.root.configure(bg=PALETTE["canvas"])

    def _configure_ttk(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Folio.Vertical.TScrollbar",
            background=PALETTE["well"],
            troughcolor=PALETTE["surface"],
            bordercolor=PALETTE["surface"],
            arrowcolor=PALETTE["ink_muted"],
            relief="flat",
        )

    def _card(self, parent: tk.Widget) -> tk.Frame:
        return tk.Frame(
            parent,
            bg=PALETTE["surface"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            highlightcolor=PALETTE["border"],
        )

    def _build_layout(self) -> None:
        # Outer Padding Shell
        shell = tk.Frame(self.root, bg=PALETTE["canvas"])
        shell.pack(fill="both", expand=True, padx=24, pady=(20, 14))

        # ── Top Bar ──────────────────────────────────────────────────────────
        topbar = tk.Frame(shell, bg=PALETTE["canvas"])
        topbar.pack(fill="x", pady=(0, 14))

        brand_col = tk.Frame(topbar, bg=PALETTE["canvas"])
        brand_col.pack(side="left", anchor="w")

        title_row = tk.Frame(brand_col, bg=PALETTE["canvas"])
        title_row.pack(anchor="w")

        self.status_dot = tk.Canvas(
            title_row, width=16, height=16, bg=PALETTE["canvas"], highlightthickness=0
        )
        self.status_dot.pack(side="left", padx=(0, 8), pady=(2, 0))
        self._draw_status_dot(False)

        tk.Label(
            title_row,
            text="Folio Organizer",
            font=self.fonts["title"],
            bg=PALETTE["canvas"],
            fg=PALETTE["ink_primary"],
        ).pack(side="left")

        tk.Label(
            brand_col,
            text="Automated file routing with content inspection & background watch",
            font=self.fonts["body"],
            bg=PALETTE["canvas"],
            fg=PALETTE["ink_secondary"],
        ).pack(anchor="w", pady=(2, 0))

        actions_col = tk.Frame(topbar, bg=PALETTE["canvas"])
        actions_col.pack(side="right", anchor="e")

        FlatButton(
            actions_col,
            text="Preview Moves",
            command=lambda: self._run_organize_async(dry_run=True),
            variant="secondary",
            font=self.fonts["body_bold"],
            padx=14,
            pady=7,
        ).pack(side="left", padx=(0, 10))

        FlatButton(
            actions_col,
            text="Organize Now",
            command=lambda: self._run_organize_async(dry_run=False),
            variant="primary",
            font=self.fonts["body_bold"],
            padx=16,
            pady=7,
        ).pack(side="left")

        # Hairline divider below topbar
        tk.Frame(shell, bg=PALETTE["border"], height=1).pack(fill="x", pady=(0, 18))

        # ── Asymmetric 2-Column Console ─────────────────────────────────────
        body = tk.Frame(shell, bg=PALETTE["canvas"])
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=0, minsize=330)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        # Left Control Rail
        self._build_left_rail(body)

        # Right Workspace
        self._build_right_workspace(body)

        # ── Footer Toast Bar ────────────────────────────────────────────────
        footer = tk.Frame(shell, bg=PALETTE["canvas"], height=28)
        footer.pack(fill="x", pady=(10, 0))
        footer.pack_propagate(False)

        self.toast_label = tk.Label(
            footer,
            text="Ready — edits are saved to config.json and picked up live by the watcher.",
            font=self.fonts["mono_small"],
            bg=PALETTE["canvas"],
            fg=PALETTE["ink_muted"],
            anchor="w",
        )
        self.toast_label.pack(side="left", fill="x", expand=True)

        tk.Label(
            footer,
            text="PYTHON 3.12 · ZERO DEPENDENCIES",
            font=self.fonts["tech"],
            bg=PALETTE["canvas"],
            fg=PALETTE["ink_muted"],
        ).pack(side="right")

    def _build_left_rail(self, parent: tk.Widget) -> None:
        rail = self._card(parent)
        rail.grid(row=0, column=0, sticky="nsew", padx=(0, 20))

        # Section 01: Target Direction
        sec1 = tk.Frame(rail, bg=PALETTE["surface"])
        sec1.pack(fill="x", padx=18, pady=18)

        tk.Label(
            sec1,
            text="01 / TARGET DIRECTION",
            font=self.fonts["tech"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_muted"],
        ).pack(anchor="w", pady=(0, 8))

        src_row = tk.Frame(sec1, bg=PALETTE["surface"])
        src_row.pack(fill="x")

        self.source_var = tk.StringVar()
        self.source_entry = StyledEntry(src_row, font=self.fonts["mono"], textvariable=self.source_var)
        self.source_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        FlatButton(
            src_row,
            text="Browse",
            command=self._browse_source,
            variant="secondary",
            font=self.fonts["body_bold"],
            padx=12,
            pady=6,
        ).pack(side="right")

        # Fallback + Poll row
        sub_row = tk.Frame(sec1, bg=PALETTE["surface"])
        sub_row.pack(fill="x", pady=(12, 0))
        sub_row.columnconfigure(0, weight=1)
        sub_row.columnconfigure(1, weight=0, minsize=90)

        fb_col = tk.Frame(sub_row, bg=PALETTE["surface"])
        fb_col.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        tk.Label(
            fb_col,
            text="FALLBACK FOLDER",
            font=self.fonts["tech"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_muted"],
        ).pack(anchor="w", pady=(0, 5))
        self.fallback_var = tk.StringVar()
        StyledEntry(fb_col, font=self.fonts["mono"], textvariable=self.fallback_var).pack(fill="x")

        poll_col = tk.Frame(sub_row, bg=PALETTE["surface"])
        poll_col.grid(row=0, column=1, sticky="ew")
        tk.Label(
            poll_col,
            text="POLL (SEC)",
            font=self.fonts["tech"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_muted"],
        ).pack(anchor="w", pady=(0, 5))
        self.interval_var = tk.StringVar()
        StyledEntry(poll_col, font=self.fonts["mono"], textvariable=self.interval_var, width=8).pack(fill="x")

        FlatButton(
            sec1,
            text="Save Settings & Rules",
            command=self._save_from_ui,
            variant="dark",
            font=self.fonts["body_bold"],
            padx=14,
            pady=8,
        ).pack(fill="x", pady=(14, 0))

        # Hairline divider
        tk.Frame(rail, bg=PALETTE["border"], height=1).pack(fill="x")

        # Section 02: Automation Daemon
        sec2 = tk.Frame(rail, bg=PALETTE["surface"])
        sec2.pack(fill="x", padx=18, pady=18)

        tk.Label(
            sec2,
            text="02 / AUTOMATION DAEMON",
            font=self.fonts["tech"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_muted"],
        ).pack(anchor="w", pady=(0, 10))

        # Background Watch Row
        bg_row = tk.Frame(sec2, bg=PALETTE["surface"])
        bg_row.pack(fill="x", pady=(0, 12))

        bg_meta = tk.Frame(bg_row, bg=PALETTE["surface"])
        bg_meta.pack(side="left", fill="x", expand=True, padx=(0, 10))
        tk.Label(
            bg_meta,
            text="Background Watch",
            font=self.fonts["body_bold"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_primary"],
        ).pack(anchor="w")
        tk.Label(
            bg_meta,
            text="Continuously sort new files silently",
            font=self.fonts["small"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_secondary"],
        ).pack(anchor="w")
        self.pid_label = tk.Label(
            bg_meta,
            text="IDLE",
            font=self.fonts["mono_small"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_muted"],
        )
        self.pid_label.pack(anchor="w", pady=(3, 0))

        self.bg_switch = PillSwitch(bg_row, initial=False, command=self._toggle_background)
        self.bg_switch.pack(side="right", anchor="center")

        tk.Frame(sec2, bg=PALETTE["border"], height=1).pack(fill="x", pady=(0, 12))

        # Auto-Start Row
        st_row = tk.Frame(sec2, bg=PALETTE["surface"])
        st_row.pack(fill="x")

        st_meta = tk.Frame(st_row, bg=PALETTE["surface"])
        st_meta.pack(side="left", fill="x", expand=True, padx=(0, 10))
        tk.Label(
            st_meta,
            text="Auto-Start on Login",
            font=self.fonts["body_bold"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_primary"],
        ).pack(anchor="w")
        tk.Label(
            st_meta,
            text="Register Windows Task Scheduler job",
            font=self.fonts["small"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_secondary"],
        ).pack(anchor="w")

        self.startup_switch = PillSwitch(st_row, initial=False, command=self._toggle_startup)
        self.startup_switch.pack(side="right", anchor="center")

    def _build_right_workspace(self, parent: tk.Widget) -> None:
        workspace = tk.Frame(parent, bg=PALETTE["canvas"])
        workspace.grid(row=0, column=1, sticky="nsew")
        workspace.rowconfigure(0, weight=3)
        workspace.rowconfigure(1, weight=2)
        workspace.columnconfigure(0, weight=1)

        # ── Section 03: Category Rules Card ─────────────────────────────────
        rules_card = self._card(workspace)
        rules_card.grid(row=0, column=0, sticky="nsew", pady=(0, 16))

        rules_head = tk.Frame(rules_card, bg=PALETTE["surface"])
        rules_head.pack(fill="x", padx=18, pady=(16, 10))

        head_left = tk.Frame(rules_head, bg=PALETTE["surface"])
        head_left.pack(side="left")
        tk.Label(
            head_left,
            text="03 / SELF-SET FOLDERS & ROUTING",
            font=self.fonts["tech"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_muted"],
        ).pack(anchor="w")
        tk.Label(
            head_left,
            text="Category Rules",
            font=self.fonts["h2"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_primary"],
        ).pack(anchor="w")

        FlatButton(
            rules_head,
            text="+ Add Folder",
            command=self._add_rule_row,
            variant="secondary",
            font=self.fonts["body_bold"],
            padx=12,
            pady=5,
        ).pack(side="right", anchor="s")

        # Table Header
        col_head = tk.Frame(rules_card, bg=PALETTE["surface"])
        col_head.pack(fill="x", padx=18, pady=(0, 6))
        col_head.columnconfigure(0, weight=2, uniform="cols")
        col_head.columnconfigure(1, weight=4, uniform="cols")
        col_head.columnconfigure(2, weight=4, uniform="cols")
        col_head.columnconfigure(3, weight=0, minsize=34)

        for idx, text in enumerate(("FOLDER NAME", "EXTENSIONS (COMMA-SEPARATED)", "CUSTOM DESTINATION (OPTIONAL)")):
            tk.Label(
                col_head,
                text=text,
                font=self.fonts["tech"],
                bg=PALETTE["surface"],
                fg=PALETTE["ink_muted"],
                anchor="w",
            ).grid(row=0, column=idx, sticky="ew", padx=(0, 8))

        tk.Frame(rules_card, bg=PALETTE["border"], height=1).pack(fill="x", padx=18)

        # Scrollable Rules Container
        scroll_wrap = tk.Frame(rules_card, bg=PALETTE["surface"])
        scroll_wrap.pack(fill="both", expand=True, padx=18, pady=(6, 12))

        self.rules_canvas = tk.Canvas(
            scroll_wrap, bg=PALETTE["surface"], highlightthickness=0, bd=0
        )
        rules_scroll = ttk.Scrollbar(
            scroll_wrap,
            orient="vertical",
            command=self.rules_canvas.yview,
            style="Folio.Vertical.TScrollbar",
        )
        self.rules_inner = tk.Frame(self.rules_canvas, bg=PALETTE["surface"])
        self.rules_inner_id = self.rules_canvas.create_window(
            (0, 0), window=self.rules_inner, anchor="nw"
        )

        self.rules_canvas.configure(yscrollcommand=rules_scroll.set)
        self.rules_canvas.pack(side="left", fill="both", expand=True)
        rules_scroll.pack(side="right", fill="y")

        self.rules_inner.bind(
            "<Configure>",
            lambda _e: self.rules_canvas.configure(scrollregion=self.rules_canvas.bbox("all")),
        )
        self.rules_canvas.bind(
            "<Configure>",
            lambda e: self.rules_canvas.itemconfigure(self.rules_inner_id, width=e.width),
        )
        self.rules_canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        # ── Section 04: Inspection Output / Activity Feed ───────────────────
        log_card = self._card(workspace)
        log_card.grid(row=1, column=0, sticky="nsew")

        log_head = tk.Frame(log_card, bg=PALETTE["surface"])
        log_head.pack(fill="x", padx=18, pady=(14, 10))

        log_left = tk.Frame(log_head, bg=PALETTE["surface"])
        log_left.pack(side="left")
        tk.Label(
            log_left,
            text="04 / INSPECTION OUTPUT",
            font=self.fonts["tech"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_muted"],
        ).pack(anchor="w")
        tk.Label(
            log_left,
            text="Activity Feed",
            font=self.fonts["h2"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_primary"],
        ).pack(anchor="w")

        self.log_count_label = tk.Label(
            log_head,
            text="0 ITEMS",
            font=self.fonts["tech"],
            bg=PALETTE["surface"],
            fg=PALETTE["ink_muted"],
        )
        self.log_count_label.pack(side="right", anchor="s")

        log_box_wrap = tk.Frame(
            log_card,
            bg=PALETTE["canvas"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
        )
        log_box_wrap.pack(fill="both", expand=True, padx=18, pady=(0, 16))

        self.log_text = tk.Text(
            log_box_wrap,
            font=self.fonts["mono_small"],
            bg=PALETTE["canvas"],
            fg=PALETTE["ink_primary"],
            relief="flat",
            bd=0,
            wrap="word",
            state="disabled",
            padx=12,
            pady=10,
            height=8,
        )
        log_scroll = ttk.Scrollbar(
            log_box_wrap,
            orient="vertical",
            command=self.log_text.yview,
            style="Folio.Vertical.TScrollbar",
        )
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.tag_configure("muted", foreground=PALETTE["ink_muted"])
        self.log_text.tag_configure("tag_preview", foreground=PALETTE["ink_primary"], font=self.fonts["tech"])
        self.log_text.tag_configure("tag_moved", foreground=PALETTE["live"], font=self.fonts["tech"])
        self.log_text.tag_configure("reason", foreground=PALETTE["ink_secondary"])

        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")

        self._set_log_placeholder(
            'Run "Preview Moves" to inspect files before moving, or "Organize Now" to apply immediately.'
        )

    # -----------------------------------------------------------------------
    # UI Helpers & Data Binding
    # -----------------------------------------------------------------------

    def _on_mousewheel(self, event: tk.Event[Any]) -> None:
        widget = self.root.winfo_containing(event.x_root, event.y_root)
        if widget is None:
            return
        if str(widget).startswith(str(self.rules_canvas)):
            self.rules_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _draw_status_dot(self, live: bool) -> None:
        self.status_dot.delete("all")
        if live:
            self.status_dot.create_oval(1, 1, 15, 15, fill=PALETTE["live_bg"], outline="")
            self.status_dot.create_oval(4, 4, 12, 12, fill=PALETTE["live"], outline="")
        else:
            self.status_dot.create_oval(4, 4, 12, 12, fill=PALETTE["ink_muted"], outline="")

    def _toast(self, message: str, accent: bool = False) -> None:
        if self._toast_after_id:
            self.root.after_cancel(self._toast_after_id)
        self.toast_label.configure(
            text=message,
            fg=PALETTE["accent"] if accent else PALETTE["ink_primary"],
        )
        self._toast_after_id = self.root.after(
            3500,
            lambda: self.toast_label.configure(fg=PALETTE["ink_muted"]),
        )

    def _populate_from_config(self) -> None:
        self.source_var.set(self.config.get("source_dir", ""))
        self.fallback_var.set(self.config.get("default_folder", "Other"))
        self.interval_var.set(str(self.config.get("interval", 2.0)))
        self._render_rules(self.config.get("rules", []))

    def _render_rules(self, rules: list[dict[str, Any]]) -> None:
        for row in self.rule_rows:
            row["frame"].destroy()
        self.rule_rows.clear()

        for rule in rules:
            self._append_rule_widget(
                name=rule.get("name", ""),
                extensions=", ".join(rule.get("extensions", [])),
                destination=rule.get("destination", ""),
            )

    def _append_rule_widget(self, name: str = "", extensions: str = "", destination: str = "") -> None:
        row_frame = tk.Frame(self.rules_inner, bg=PALETTE["surface"])
        row_frame.pack(fill="x", pady=4)
        row_frame.columnconfigure(0, weight=2, uniform="cols")
        row_frame.columnconfigure(1, weight=4, uniform="cols")
        row_frame.columnconfigure(2, weight=4, uniform="cols")
        row_frame.columnconfigure(3, weight=0, minsize=34)

        name_var = tk.StringVar(value=name)
        ext_var = tk.StringVar(value=extensions)
        dest_var = tk.StringVar(value=destination)

        name_entry = StyledEntry(row_frame, font=self.fonts["mono"], textvariable=name_var)
        name_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        ext_entry = StyledEntry(row_frame, font=self.fonts["mono"], textvariable=ext_var)
        ext_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8))

        dest_cell = tk.Frame(row_frame, bg=PALETTE["surface"])
        dest_cell.grid(row=0, column=2, sticky="ew", padx=(0, 8))

        dest_entry = StyledEntry(dest_cell, font=self.fonts["mono"], textvariable=dest_var)
        dest_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))

        def pick_dest() -> None:
            initial = dest_var.get().strip() or self.source_var.get().strip() or os.path.expanduser("~")
            chosen = filedialog.askdirectory(initialdir=initial, title="Select Custom Destination Folder")
            if chosen:
                dest_var.set(chosen)
                self._toast(f"Destination set for {name_var.get() or 'folder'} — click Save to apply")

        FlatButton(
            dest_cell,
            text="Dir",
            command=pick_dest,
            variant="secondary",
            font=self.fonts["small"],
            padx=8,
            pady=5,
        ).pack(side="right")

        row_record = {
            "frame": row_frame,
            "name": name_var,
            "extensions": ext_var,
            "destination": dest_var,
            "name_entry": name_entry,
        }

        def remove_row() -> None:
            row_frame.destroy()
            if row_record in self.rule_rows:
                self.rule_rows.remove(row_record)

        FlatButton(
            row_frame,
            text="✕",
            command=remove_row,
            variant="ghost",
            font=self.fonts["body_bold"],
            padx=6,
            pady=4,
        ).grid(row=0, column=3, sticky="e")

        self.rule_rows.append(row_record)

    def _add_rule_row(self) -> None:
        self._append_rule_widget()
        self.rules_canvas.update_idletasks()
        self.rules_canvas.yview_moveto(1.0)
        if self.rule_rows:
            self.rule_rows[-1]["name_entry"].entry.focus_set()

    def _read_config_from_ui(self) -> dict[str, Any]:
        rules: list[dict[str, Any]] = []
        for row in self.rule_rows:
            name = row["name"].get().strip()
            if not name:
                continue
            raw_exts = row["extensions"].get()
            extensions = [item.strip() for item in raw_exts.split(",") if item.strip()]
            destination = row["destination"].get().strip()
            rules.append({"name": name, "extensions": extensions, "destination": destination})

        try:
            interval = float(self.interval_var.get().strip())
        except ValueError:
            interval = 2.0

        return {
            **self.config,
            "source_dir": self.source_var.get().strip(),
            "default_folder": self.fallback_var.get().strip() or "Other",
            "interval": max(0.5, interval),
            "rules": rules,
        }

    # -----------------------------------------------------------------------
    # Actions & Event Handlers
    # -----------------------------------------------------------------------

    def _browse_source(self) -> None:
        initial = self.source_var.get().strip() or os.path.expanduser("~")
        chosen = filedialog.askdirectory(initialdir=initial, title="Select Target Folder to Organize")
        if chosen:
            self.source_var.set(chosen)
            self._toast("Target folder selected — click Save Settings & Rules to apply")

    def _save_from_ui(self, silent: bool = False) -> dict[str, Any]:
        payload = self._read_config_from_ui()
        self.config = save_config(payload)
        self._populate_from_config()
        if not silent:
            self._toast("Settings & folder rules saved to config.json")
        return self.config

    def _set_log_placeholder(self, text: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", tk.END)
        self.log_text.insert(tk.END, text, "muted")
        self.log_text.configure(state="disabled")

    def _run_organize_async(self, dry_run: bool) -> None:
        cfg = self._save_from_ui(silent=True)
        self._toast("Inspecting files..." if dry_run else "Organizing files...")

        def worker() -> None:
            actions = organize_downloads(dry_run=dry_run, config=cfg)
            self.root.after(0, lambda: self._render_actions(actions, dry_run))

        threading.Thread(target=worker, daemon=True).start()

    def _render_actions(self, actions: list[dict[str, str]], dry_run: bool) -> None:
        count = len(actions)
        self.log_count_label.configure(text=f"{count} ITEM{'S' if count != 1 else ''}")

        if count == 0:
            self._set_log_placeholder(f"No loose files waiting in {self.config.get('source_dir', '')}.")
            self._toast("Preview complete — folder is clean" if dry_run else "Nothing to move")
            return

        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", tk.END)
        for idx, action in enumerate(actions):
            prefix = "[PREVIEW] " if dry_run else "[MOVED]   "
            tag = "tag_preview" if dry_run else "tag_moved"
            self.log_text.insert(tk.END, prefix, tag)
            self.log_text.insert(tk.END, f"{action['file']}  →  {action['destination']}  ")
            self.log_text.insert(tk.END, f"({action['reason']})", "reason")
            if idx < count - 1:
                self.log_text.insert(tk.END, "\n")
        self.log_text.configure(state="disabled")

        self._toast(
            f"Previewed {count} file(s)" if dry_run else f"Organized {count} file(s) successfully"
        )

    def _refresh_daemon_status(self) -> None:
        bg = get_background_status()
        running = bool(bg["running"])
        self.bg_switch.set(running)
        self._draw_status_dot(running)
        if running:
            self.pid_label.configure(text=f"ACTIVE · PID {bg['pid']}", fg=PALETTE["live"])
        else:
            self.pid_label.configure(text="IDLE", fg=PALETTE["ink_muted"])

        startup = get_startup_status()
        self.startup_switch.set(startup)

    def _schedule_status_poll(self) -> None:
        self.root.after(4000, self._poll_status)

    def _poll_status(self) -> None:
        self._refresh_daemon_status()
        self._schedule_status_poll()

    def _toggle_background(self, enable: bool) -> None:
        self._save_from_ui(silent=True)
        status = start_background_watcher() if enable else stop_background_watcher()
        self._refresh_daemon_status()
        if status["running"]:
            self._toast(f"Background watch started (PID {status['pid']})")
        else:
            self._toast("Background watch stopped")

    def _toggle_startup(self, enable: bool) -> None:
        enabled, err = set_startup_enabled(enable)
        self.startup_switch.set(enabled)
        if err:
            self._toast(f"Startup error: {err}", accent=True)
        else:
            self._toast(
                "Auto-start on Windows login enabled"
                if enabled
                else "Auto-start on login removed"
            )


def main() -> None:
    enable_high_dpi()
    root = tk.Tk()
    FolioApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()