<div align="center">

# FOLIO

**Automated File Routing with Content Inspection & Precision Desktop Control Console**

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-161615?style=flat-square&logo=python&logoColor=FAF9F6)](https://www.python.org/)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero%20Stdlib%20Only-2A6F4E?style=flat-square)](https://docs.python.org/3/library/)
[![Managed with uv](https://img.shields.io/badge/Package%20Manager-uv-E54D2E?style=flat-square)](https://github.com/astral-sh/uv)
[![Platform: Windows / Cross-Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-5C5A54?style=flat-square)](#)

*A zero-dependency local automation daemon and desktop control console that keeps your Downloads folder organized in real time—by inspecting what is actually inside your files.*

[Quick Start](#-quick-start) • [Desktop Console](#-desktop-control-console) • [Content Inspection](#-how-content-inspection-works) • [CLI Reference](#-cli-reference) • [Project Structure](#-project-structure)

</div>

---

## Overview

Most file organizers blindly trust file extensions. If a file is saved without an extension or mislabeled, it gets dumped into a generic folder—or worse, moved while your browser is still downloading it.

**Folio** solves both problems while pairing a headless background watcher with an **Operate-Mode Desktop Console**:

- **Deep Content Inspection** — Peeks inside ZIP containers (`word/`, `xl/`, `ppt/`) and reads binary magic headers (`%PDF-`, `MZ`, PNG/JPEG/GIF) so mislabeled or extensionless files still land in the right directory.
- **Download-Safe Polling** — Automatically ignores active browser partial files (`.crdownload`, `.part`, `.tmp`, `.download`) and verifies file-size stability before moving.
- **Zero Third-Party Dependencies** — Built entirely on the **Python 3.12 standard library** (`os`, `shutil`, `zipfile`, `http.server`, `tkinter`, `json`, `subprocess`). Fast startup, minimal memory footprint.
- **Tactile Desktop Control Console** — A local web UI (`127.0.0.1:8765`) designed with warm mineral-paper surfaces (`#F4F3EF`), crisp ink typography (`Instrument Sans` + `JetBrains Mono`), native OS folder pickers, and one-click background/auto-startup toggles.

---

## ✨ Key Features

| Capability | Description |
| :--- | :--- |
| **Self-Set Folders & Custom Destinations** | Define your own category folders, extension lists, and optional custom target paths anywhere on your drive. |
| **Live Background Daemon** | Launch a detached, windowless `pythonw.exe` background watcher directly from the UI with live `PID` status tracking. |
| **Auto-Start on Windows Login** | Register or remove a native Windows Task Scheduler logon trigger (`DownloadsFileOrganizer`) with a single toggle. |
| **Dry-Run Preview & Audit Feed** | Preview every proposed file move—and see whether it matched by `extension`, `inspected content`, or `content override`—before touching disk. |
| **Collision-Safe Renaming** | Never overwrites existing files; automatically resolves duplicates using `filename (1).ext`, `filename (2).ext`, etc. |

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.12+**
- **[uv](https://github.com/astral-sh/uv)** (recommended) or standard `python`

### 1. Clone & Set Up Environment

```powershell
git clone https://github.com/duunkin/Automation-File-Organizer.git
cd Automation-File-Organizer

# Create virtual environment with Python 3.12
uv venv --python 3.12
```

### 2. Launch the Desktop Control Console

```powershell
uv run python src/ui_server.py
```

The server binds locally to `http://127.0.0.1:8765` and opens the console in your browser automatically.

> **Tip — Standalone Desktop App Window (Windows):**
> Launch Folio without browser tabs or address bars using Edge App Mode:
> ```powershell
> Start-Process msedge "--app=http://127.0.0.1:8765"
> ```

---

## 🎛️ Desktop Control Console

The console is structured into four clear operational zones:

1. **`01 / Target Direction`** — Pick the directory to watch (defaults to `~/Downloads`) via a native OS folder picker, set your fallback folder (`Other`), and tune the polling interval.
2. **`02 / Automation Daemon`** — Toggle **Background Watch** (silent `pythonw.exe` daemon with active `PID` readout) and **Auto-Start on Login** (Windows Task Scheduler integration).
3. **`03 / Self-Set Folders & Routing`** — Add, edit, or remove category rules live. Leave *Custom Destination* blank to sort into `<Target>/<Folder Name>`, or pick any external directory.
4. **`04 / Inspection Output`** — Click **Preview Moves** for a safe dry run or **Organize Now** to execute immediately with full classification reasoning.

---

## 🔍 How Content Inspection Works

When evaluating a file, Folio runs a two-stage classification pipeline before falling back to `Other`:

1. **Extension Lookup** — Matches against your configured rules in `config.json` (PDFs, Documents, Presentations, Spreadsheets, Images, Videos, Text, Executables).
2. **Binary & Archive Inspection** — Opens the file safely in read-only mode to verify its true format:
   - **OpenXML Office Archives (`zipfile`):** Inspects internal archive paths (`word/` → `Documents`, `xl/` → `Spreadsheets`, `ppt/` → `Presentations`).
   - **Magic Byte Signatures:** Detects `%PDF-` (`PDFs`), `MZ` (`Executables`), and `PNG` / `JPEG` / `GIF` headers (`Images`).
   - **UTF-8 Text Heuristic:** Identifies extensionless plain-text notes, logs, and CSVs (`Text`).

---

## 💻 CLI Reference

Prefer working directly from the terminal or testing in an isolated sandbox? `organizer.py` and `make_sandbox.py` work standalone without starting the UI server.

### Generate a Safe Test Sandbox
Create a disposable `./test_downloads` directory pre-populated with sample files and duplicate-collision cases:

```powershell
uv run python src/make_sandbox.py
```

### Run the CLI Organizer

```powershell
# 1. Dry-run preview on the safe sandbox (no files moved)
uv run python src/organizer.py

# 2. Apply organization to the sandbox
uv run python src/organizer.py --apply

# 3. Preview moves on your real Downloads folder
uv run python src/organizer.py --target "$env:USERPROFILE\Downloads"

# 4. Watch Downloads continuously every 2 seconds
uv run python src/organizer.py --target "$env:USERPROFILE\Downloads" --watch --apply --interval 2.0
```

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--target` | `./test_downloads` | Directory to scan and organize (or uses `config.json` when driven by the UI). |
| `--apply` | `False` | Execute file moves. Omit this flag to perform a safe dry run. |
| `--watch` | `False` | Continuously poll the target directory for newly completed downloads. |
| `--interval` | `2.0` | Polling frequency in seconds when `--watch` is active. |

---

## 📁 Project Structure

```text
Automation-File-Organizer/
├── src/
│   ├── config.py          # Config schema, normalization, and config.json persistence
│   ├── organizer.py       # Core sorting engine, collision resolver & content inspector
│   ├── ui_server.py       # Local stdlib HTTP API, folder picker, daemon & Task Scheduler control
│   ├── make_sandbox.py    # Safe test directory generator for dry-run verification
│   └── ui/
│       └── index.html     # Single-file Operate-mode Control Console UI
├── config.json            # Auto-generated local rules & paths (gitignored)
├── pyproject.toml         # Project metadata (Python >= 3.12, zero external dependencies)
└── README.md
```

---

## ⚙️ Default Category Rules

On first launch, Folio initializes `config.json` with the following categories (all customizable in the UI):

- **PDFs:** `.pdf`
- **Documents:** `.doc`, `.docx`, `.odt`, `.rtf`
- **Presentations:** `.ppt`, `.pptx`, `.odp`
- **Spreadsheets:** `.xls`, `.xlsx`, `.ods`
- **Images:** `.jpg`, `.jpeg`, `.png`, `.gif`, `.webp`, `.svg`
- **Videos:** `.mp4`, `.mov`, `.avi`, `.mkv`, `.webm`
- **Text:** `.txt`, `.md`, `.csv`, `.log`
- **Executables:** `.exe`, `.msi`
- **Ignored (In-Progress):** `.crdownload`, `.part`, `.tmp`, `.download`

---

## License

MIT