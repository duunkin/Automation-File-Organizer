import json
import os
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.json"
PID_PATH = PROJECT_ROOT / ".organizer.pid"

DEFAULT_CONFIG: dict[str, Any] = {
    "source_dir": os.path.expanduser("~/Downloads"),
    "interval": 2.0,
    "default_folder": "Other",
    "ignored_extensions": [".crdownload", ".part", ".tmp", ".download"],
    "rules": [
        {"name": "PDFs", "extensions": [".pdf"], "destination": ""},
        {"name": "Documents", "extensions": [".doc", ".docx", ".odt", ".rtf"], "destination": ""},
        {"name": "Presentations", "extensions": [".ppt", ".pptx", ".odp"], "destination": ""},
        {"name": "Spreadsheets", "extensions": [".xls", ".xlsx", ".ods"], "destination": ""},
        {"name": "Images", "extensions": [".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg"], "destination": ""},
        {"name": "Videos", "extensions": [".mp4", ".mov", ".avi", ".mkv", ".webm"], "destination": ""},
        {"name": "Text", "extensions": [".txt", ".md", ".csv", ".log"], "destination": ""},
        {"name": "Executables", "extensions": [".exe", ".msi"], "destination": ""},
    ],
}


def normalize_extensions(exts: list[str]) -> list[str]:
    cleaned: list[str] = []
    for raw in exts:
        item = raw.strip().lower()
        if not item:
            continue
        if not item.startswith("."):
            item = f".{item}"
        if item not in cleaned:
            cleaned.append(item)
    return cleaned


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        save_config(DEFAULT_CONFIG)
        return json.loads(json.dumps(DEFAULT_CONFIG))

    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return json.loads(json.dumps(DEFAULT_CONFIG))

    merged = json.loads(json.dumps(DEFAULT_CONFIG))
    merged["source_dir"] = data.get("source_dir") or merged["source_dir"]
    merged["interval"] = float(data.get("interval", merged["interval"]))
    merged["default_folder"] = data.get("default_folder") or "Other"
    if isinstance(data.get("ignored_extensions"), list):
        merged["ignored_extensions"] = normalize_extensions(data["ignored_extensions"])
    if isinstance(data.get("rules"), list):
        rules = []
        for rule in data["rules"]:
            name = str(rule.get("name", "")).strip()
            if not name:
                continue
            rules.append(
                {
                    "name": name,
                    "extensions": normalize_extensions(rule.get("extensions", [])),
                    "destination": str(rule.get("destination", "")).strip(),
                }
            )
        merged["rules"] = rules
    return merged


def save_config(config: dict[str, Any]) -> dict[str, Any]:
    sanitized = {
        "source_dir": str(config.get("source_dir", DEFAULT_CONFIG["source_dir"])).strip(),
        "interval": max(0.5, float(config.get("interval", 2.0))),
        "default_folder": str(config.get("default_folder", "Other")).strip() or "Other",
        "ignored_extensions": normalize_extensions(
            config.get("ignored_extensions", DEFAULT_CONFIG["ignored_extensions"])
        ),
        "rules": [],
    }
    for rule in config.get("rules", []):
        name = str(rule.get("name", "")).strip()
        if not name:
            continue
        sanitized["rules"].append(
            {
                "name": name,
                "extensions": normalize_extensions(rule.get("extensions", [])),
                "destination": str(rule.get("destination", "")).strip(),
            }
        )

    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(sanitized, f, indent=2)
    return sanitized