<div align="center">

# Folio — Automated File Organizer

**Zero-dependency desktop file routing with content inspection, custom folder rules, and silent background watch.**

[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-161615?style=flat-square&logo=python&logoColor=FAF9F6)](https://www.python.org/)
[![UI: Native Tkinter](https://img.shields.io/badge/UI-Native%20Tkinter-E54D2E?style=flat-square)](https://docs.python.org/3/library/tkinter.html)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Stdlib%20Only-2A6F4E?style=flat-square)](#-architecture)
[![Managed with uv](https://img.shields.io/badge/Env-uv-5C5A54?style=flat-square)](https://docs.astral.sh/uv/)

</div>

---

## Overview

**Folio** keeps your `Downloads` (or any chosen directory) permanently clutter-free. Instead of blindly trusting file extensions, Folio inspects inside files—reading Office ZIP structures (`word/`, `xl/`, `ppt/`), binary magic headers (`%PDF-`, `MZ`, PNG/JPEG/GIF), and UTF-8 text—so mislabeled or extensionless files still land in the right folder.

It ships with a **native Tkinter desktop control console** (`src/app.py`) crafted with a warm mineral-paper palette, crisp hairline cards, custom pill toggles, and High-DPI Windows rendering—requiring **zero third-party packages**.

---

## Desktop Console Architecture

The Tkinter app is organized as a focused 4-zone **Precision Instrument** layout:

```text
┌────────────────────────────────────────────────────────────────────────────┐
│  ● Folio Organizer                         [ Preview Moves ] [ Organize ]  │
├──────────────────────────────┬─────────────────────────────────────────────┤
│  01 / TARGET DIRECTION       │  03 / SELF-SET FOLDERS & ROUTING  [ + Add ] │
│  [ C:\Users\...\Downloads ]  │  ┌────────────┬──────────────┬───────────┐  │
│  Fallback: Other  Poll: 2.0s │  │ PDFs       │ .pdf         │ CustomDir │  │
│  [  Save Settings & Rules  ] │  │ Documents  │ .doc, .docx  │ CustomDir │  │
│──────────────────────────────│  │ Images     │ .jpg, .png   │ CustomDir │  │
│  02 / AUTOMATION DAEMON      │  └────────────┴──────────────┴───────────┘  │
│  Background Watch     (●──)  ├─────────────────────────────────────────────┤
│  ACTIVE · PID 14820          │  04 / INSPECTION OUTPUT           3 ITEMS   │
│  Auto-Start on Login  (──●)  │  [MOVED] report.docx → Documents/ (content) │
└──────────────────────────────┴─────────────────────────────────────────────┘
```

### Key Capabilities

| Feature | Description |
| :--- | :--- |
| **Deep Content Inspection** | Detects `.docx` / `.xlsx` / `.pptx` via internal ZIP XML paths, PDFs/images/executables via magic bytes, and plain text via UTF-8 sampling. |
| **Self-Set Folders & Custom Routing** | Add, edit, or remove category folders directly in the UI—and optionally route any category to a completely different drive or directory. |
| **Safe Preview (Dry-Run)** | Inspect every proposed move and its detection reason (`extension`, `inspected content`, `content override`) before touching a single file. |
| **Collision & Partial-Download Safety** | Skips active browser downloads (`.crdownload`, `.part`, `.tmp`, `.download`), checks file-size stability before moving, and auto-renames collisions as `file (1).ext`. |
| **Silent Background Watch** | Launches a detached `pythonw.exe` watcher with live PID tracking; config edits in the UI apply live on the next polling cycle without restarting. |
| **Auto-Start on Login** | One-click toggle to register or remove a Windows Task Scheduler logon task (`DownloadsFileOrganizer`). |

---

## Quick Start

### 1. Clone & Set Up Environment

```powershell
git clone https://github.com/duunkin/Automation-File-Organizer.git
cd Automation-File-Organizer

# Create Python 3.12 virtual environment with uv
uv venv --python 3.12
```

### 2. Launch the Desktop App

```powershell
uv run python src/app.py
```

> **Tip (Windows — No Console Window):** Launch the desktop UI cleanly without a background terminal using `pythonw.exe`:
> ```powershell
> Start-Process .venv\Scripts\pythonw.exe -ArgumentList "src/app.py"
> ```

---

## CLI Usage

Prefer the terminal or scripting? `src/organizer.py` works standalone and reads the same `config.json` managed by the desktop app.

```powershell
# Preview moves in your configured target directory (safe dry-run by default)
uv run python src/organizer.py

# Apply moves immediately
uv run python src/organizer.py --apply

# Override the target directory for a one-off run
uv run python src/organizer.py --target "$env:USERPROFILE\Downloads" --apply

# Run continuous watch mode in the terminal
uv run python src/organizer.py --watch --apply --interval 2.0
```

| Flag | Description |
| :--- | :--- |
| `--target <PATH>` | Override `source_dir` from `config.json`. |
| `--apply` | Execute file moves (omitting this runs in dry-run preview mode). |
| `--watch` | Continuously poll the target directory and organize new files as they finish downloading. |
| `--interval <SEC>` | Override the polling interval in seconds (default: `2.0`). |

---

## Content Inspection Pipeline

When a loose file appears in the target directory, Folio resolves its destination in this order:

1. **ZIP Structure Check** — Opens ZIP-based containers to detect `word/` (`Documents`), `xl/` (`Spreadsheets`), and `ppt/` (`Presentations`).
2. **Magic Bytes Check** — Reads the first 16 bytes for `%PDF-` (`PDFs`), `MZ` (`Executables`), and JPEG/PNG/GIF headers (`Images`).
3. **UTF-8 Text Check** — Samples up to 2 KB to identify extensionless plain-text notes, logs, or CSVs (`Text`).
4. **Extension Match & Fallback** — Matches against your custom rules in `config.json`, falling back to `Other` (configurable).

---

## Project Structure

```text
Automation-File-Organizer/
├── src/
│   ├── app.py              # Native Tkinter desktop control console (High-DPI, custom widgets)
│   ├── organizer.py        # Core sorting engine, content inspection & CLI watch loop
│   ├── config.py           # Persistent JSON configuration loader & sanitizer
│   └── make_sandbox.py     # Disposable test folder generator for safe experimentation
├── pyproject.toml          # uv / Python 3.12 project metadata
├── .gitignore              # Excludes .venv/, config.json, .organizer.pid, test_downloads/
└── README.md
```

---

## Safe Sandbox Testing

Want to test new rules before pointing at your real `Downloads` folder?

```powershell
# 1. Generate sample files + a duplicate collision test inside ./test_downloads
uv run python src/make_sandbox.py

# 2. Preview moves against the sandbox
uv run python src/organizer.py --target test_downloads

# 3. Execute moves inside the sandbox
uv run python src/organizer.py --target test_downloads --apply
```

---

<div align="center">
  <sub>Built with Python 3.12 standard library (<code>tkinter</code>, <code>os</code>, <code>shutil</code>, <code>zipfile</code>, <code>subprocess</code>).</sub>
</div>