import json
import os
import subprocess
import sys
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from config import PID_PATH, PROJECT_ROOT, load_config, save_config
from organizer import organize_downloads

UI_DIR = Path(__file__).resolve().parent / "ui"
TASK_NAME = "DownloadsFileOrganizer"
HOST = "127.0.0.1"
PORT = 8765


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


def get_background_status() -> dict[str, object]:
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


def start_background_watcher() -> dict[str, object]:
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


def stop_background_watcher() -> dict[str, object]:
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


def set_startup_enabled(enable: bool) -> dict[str, object]:
    if os.name != "nt":
        return {"enabled": False, "error": "Auto-startup toggle is configured for Windows Task Scheduler."}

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
            return {"enabled": get_startup_status(), "error": res.stderr.strip() or "Failed to register task."}
    else:
        subprocess.run(
            ["schtasks", "/Delete", "/TN", TASK_NAME, "/F"],
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

    return {"enabled": get_startup_status()}


def browse_directory(initial_dir: str = "") -> str:
    helper = (
        "import os, sys, tkinter as tk, tkinter.filedialog as fd; "
        "root = tk.Tk(); root.withdraw(); root.attributes('-topmost', True); "
        "init = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else os.path.expanduser('~'); "
        "chosen = fd.askdirectory(initialdir=init, title='Select Folder'); "
        "print(chosen or '')"
    )
    res = subprocess.run(
        [sys.executable, "-c", helper, os.path.expanduser(initial_dir or "")],
        capture_output=True,
        text=True,
    )
    return res.stdout.strip()


class OrganizerHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

    def _send_json(self, payload: dict[str, object], status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, object]:
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            html_file = UI_DIR / "index.html"
            content = html_file.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if self.path == "/api/state":
            self._send_json(
                {
                    "config": load_config(),
                    "background": get_background_status(),
                    "startup": get_startup_status(),
                }
            )
            return

        self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        data = self._read_json()

        if self.path == "/api/config":
            saved = save_config(data)
            self._send_json({"config": saved})
            return

        if self.path == "/api/browse":
            chosen = browse_directory(str(data.get("initial_dir", "")))
            self._send_json({"path": chosen})
            return

        if self.path == "/api/run":
            dry_run = bool(data.get("dry_run", True))
            cfg = load_config()
            actions = organize_downloads(dry_run=dry_run, config=cfg)
            self._send_json({"actions": actions, "dry_run": dry_run})
            return

        if self.path == "/api/background":
            enable = bool(data.get("enable", False))
            status = start_background_watcher() if enable else stop_background_watcher()
            self._send_json({"background": status})
            return

        if self.path == "/api/startup":
            enable = bool(data.get("enable", False))
            result = set_startup_enabled(enable)
            self._send_json(result)
            return

        self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), OrganizerHandler)
    url = f"http://{HOST}:{PORT}"
    print(f"Organizer Console running at {url}")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nConsole closed.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()