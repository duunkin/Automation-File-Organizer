import argparse
import os
import shutil
import time
import zipfile
from typing import Any

from config import load_config


def get_rule_by_extension(filename: str, rules: list[dict[str, Any]]) -> dict[str, Any] | None:
    _, ext = os.path.splitext(filename)
    ext = ext.lower()
    for rule in rules:
        if ext in rule["extensions"]:
            return rule
    return None


def inspect_file_content(file_path: str) -> str | None:
    """Inspect inside a file to determine its real category when extension is missing/ambiguous."""
    try:
        if zipfile.is_zipfile(file_path):
            with zipfile.ZipFile(file_path, "r") as zf:
                names = set(zf.namelist())
                if any(n.startswith("word/") for n in names):
                    return "Documents"
                if any(n.startswith("xl/") for n in names):
                    return "Spreadsheets"
                if any(n.startswith("ppt/") for n in names):
                    return "Presentations"

        with open(file_path, "rb") as f:
            header = f.read(16)

        if header.startswith(b"%PDF-"):
            return "PDFs"
        if header.startswith(b"MZ"):
            return "Executables"
        if header.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"GIF87a", b"GIF89a")):
            return "Images"

        with open(file_path, "r", encoding="utf-8") as tf:
            sample = tf.read(2048)
            if sample and "\x00" not in sample:
                return "Text"
    except (OSError, UnicodeDecodeError, zipfile.BadZipFile):
        pass

    return None


def find_rule_by_name(name: str, rules: list[dict[str, Any]]) -> dict[str, Any] | None:
    for rule in rules:
        if rule["name"].lower() == name.lower():
            return rule
    return None


def determine_destination(
    file_path: str,
    filename: str,
    source_dir: str,
    config: dict[str, Any],
) -> tuple[str, str, str]:
    """Return (category_name, dest_folder_path, reason)."""
    rules = config["rules"]
    ext_rule = get_rule_by_extension(filename, rules)
    ext_category = ext_rule["name"] if ext_rule else None
    inspected_category = inspect_file_content(file_path)

    chosen_name = config.get("default_folder", "Other")
    reason = "fallback"

    if inspected_category and inspected_category != ext_category:
        if ext_category is None:
            chosen_name = inspected_category
            reason = "inspected content"
        elif inspected_category in {"PDFs", "Executables", "Images", "Text"}:
            chosen_name = inspected_category
            reason = f"content override (was {ext_category})"
        else:
            chosen_name = ext_category
            reason = "extension"
    elif ext_category:
        chosen_name = ext_category
        reason = "extension"
    elif inspected_category:
        chosen_name = inspected_category
        reason = "inspected content"

    matched_rule = find_rule_by_name(chosen_name, rules)
    if matched_rule and matched_rule.get("destination"):
        dest_folder = os.path.expanduser(matched_rule["destination"])
    else:
        dest_folder = os.path.join(source_dir, chosen_name)

    return chosen_name, dest_folder, reason


def resolve_collision(dest_folder: str, filename: str) -> str:
    target_path = os.path.join(dest_folder, filename)
    if not os.path.exists(target_path):
        return target_path

    base, ext = os.path.splitext(filename)
    counter = 1
    while True:
        candidate = os.path.join(dest_folder, f"{base} ({counter}){ext}")
        if not os.path.exists(candidate):
            return candidate
        counter += 1


def is_file_ready(file_path: str, wait_seconds: float = 0.5) -> bool:
    try:
        size_first = os.path.getsize(file_path)
        time.sleep(wait_seconds)
        size_second = os.path.getsize(file_path)
        return size_first == size_second
    except OSError:
        return False


def organize_downloads(
    source_dir: str | None = None,
    dry_run: bool = True,
    check_ready: bool = False,
    config: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    cfg = config or load_config()
    target_dir = os.path.expanduser(source_dir or cfg["source_dir"])
    ignored_exts = set(cfg.get("ignored_extensions", []))
    actions: list[dict[str, str]] = []

    if not os.path.isdir(target_dir):
        print(f"Directory does not exist: {target_dir}")
        return actions

    for entry in os.listdir(target_dir):
        source_path = os.path.join(target_dir, entry)
        _, ext = os.path.splitext(entry)
        ext = ext.lower()

        if not os.path.isfile(source_path) or entry.startswith(".") or ext in ignored_exts:
            continue

        if check_ready and not is_file_ready(source_path):
            continue

        category, dest_folder, reason = determine_destination(source_path, entry, target_dir, cfg)
        dest_path = resolve_collision(dest_folder, entry)

        action = {
            "file": entry,
            "category": category,
            "destination": dest_path,
            "reason": reason,
            "status": "preview" if dry_run else "moved",
        }
        actions.append(action)

        if dry_run:
            print(f"[DRY RUN] {entry} -> {dest_path} ({reason})")
        else:
            os.makedirs(dest_folder, exist_ok=True)
            shutil.move(source_path, dest_path)
            print(f"[MOVED] {entry} -> {dest_path} ({reason})")

    return actions


def watch_downloads(
    source_dir: str | None = None,
    interval: float | None = None,
    dry_run: bool = False,
) -> None:
    cfg = load_config()
    active_dir = source_dir or cfg["source_dir"]
    active_interval = interval if interval is not None else float(cfg.get("interval", 2.0))
    print(f"Watching '{active_dir}' every {active_interval}s (dry_run={dry_run}).")
    try:
        while True:
            # Reload config each cycle so UI edits apply live without restarting
            live_cfg = load_config()
            live_dir = source_dir or live_cfg["source_dir"]
            live_interval = interval if interval is not None else float(live_cfg.get("interval", 2.0))
            organize_downloads(source_dir=live_dir, dry_run=dry_run, check_ready=True, config=live_cfg)
            time.sleep(live_interval)
    except KeyboardInterrupt:
        print("\nStopped watching.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Organize files by extension and content.")
    parser.add_argument("--target", default=None, help="Override target directory from config.json.")
    parser.add_argument("--apply", action="store_true", help="Actually move files.")
    parser.add_argument("--watch", action="store_true", help="Run continuously in a loop.")
    parser.add_argument("--interval", type=float, default=None, help="Polling interval in seconds.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    dry_run = not args.apply
    if args.watch:
        watch_downloads(source_dir=args.target, interval=args.interval, dry_run=dry_run)
    else:
        organize_downloads(source_dir=args.target, dry_run=dry_run)