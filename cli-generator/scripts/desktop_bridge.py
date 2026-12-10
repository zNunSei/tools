#!/usr/bin/env python3
"""
Desktop Apps Bridge
Seamless interaction with local desktop applications installed on the system:
- Sublime Text (open files directly at line/col, add folders to workspace)
- Zen Browser (open dashboards, Graphify visualizations, local web servers)
- Windows System Tools
"""

import sys
import os
import subprocess
import argparse
from pathlib import Path

SUBLIME_EXE = Path(r"C:\Program Files\Sublime Text\subl.exe")
ZEN_CANDIDATES = [
    Path(r"C:\Program Files\Zen Browser\zen.exe"),
    Path(os.path.expanduser(r"~\AppData\Local\Programs\zen\zen.exe")),
    Path(r"C:\Program Files (x86)\Zen Browser\zen.exe"),
]

def find_zen() -> Path:
    for c in ZEN_CANDIDATES:
        if c.exists():
            return c
    return None

def open_sublime(path: str, line: int = None, col: int = None, add_folder: bool = False):
    if not SUBLIME_EXE.exists():
        print(f"[ERROR] Sublime Text binary not found at: {SUBLIME_EXE}", file=sys.stderr)
        return 1

    target = str(Path(path).resolve())
    if line is not None:
        if col is not None:
            target = f"{target}:{line}:{col}"
        else:
            target = f"{target}:{line}"

    cmd = [str(SUBLIME_EXE)]
    if add_folder:
        cmd.append("-a")
    cmd.append(target)

    try:
        subprocess.Popen(cmd, close_fds=True)
        print(f"[SUBLIME] Opened: {target}")
        return 0
    except Exception as e:
        print(f"[ERROR] Failed to launch Sublime Text: {e}", file=sys.stderr)
        return 1

def open_zen(url_or_path: str, new_window: bool = False, private: bool = False):
    zen_exe = find_zen()
    if not zen_exe:
        print(f"[WARN] Zen Browser not found, opening with system default handler...")
        os.startfile(url_or_path)
        return 0

    cmd = [str(zen_exe)]
    if new_window:
        cmd.append("--new-window")
    if private:
        cmd.append("--private-window")
    cmd.append(url_or_path)

    try:
        subprocess.Popen(cmd, close_fds=True)
        print(f"[ZEN] Opened URL/Path: {url_or_path}")
        return 0
    except Exception as e:
        print(f"[ERROR] Failed to launch Zen Browser: {e}", file=sys.stderr)
        return 1

def main():
    parser = argparse.ArgumentParser(description="Desktop Apps CLI Bridge (Sublime Text, Zen Browser)")
    subparsers = parser.add_subparsers(dest="app", help="Target application")

    # Sublime parser
    subl_p = subparsers.add_parser("subl", help="Open in Sublime Text")
    subl_p.add_argument("path", help="File or folder path")
    subl_p.add_argument("-l", "--line", type=int, help="Jump to specific line number")
    subl_p.add_argument("-c", "--col", type=int, help="Jump to specific column")
    subl_p.add_argument("-a", "--add", action="store_true", help="Add folder to current window")

    # Zen browser parser
    zen_p = subparsers.add_parser("zen", help="Open in Zen Browser")
    zen_p.add_argument("url", help="URL or local HTML file path")
    zen_p.add_argument("--new-window", action="store_true", help="Open in new window")
    zen_p.add_argument("--private", action="store_true", help="Open in private window")

    # Status parser
    subparsers.add_parser("status", help="Check status of desktop app binaries")

    args = parser.parse_args()

    if not args.app or args.app == "status":
        zen_exe = find_zen()
        print("Desktop Apps Status:")
        print(f"  - Sublime Text : [{'INSTALLED' if SUBLIME_EXE.exists() else 'MISSING'}] {SUBLIME_EXE}")
        print(f"  - Zen Browser  : [{'INSTALLED' if zen_exe else 'MISSING'}] {zen_exe if zen_exe else 'Not found'}")
        return 0

    if args.app == "subl":
        return open_sublime(args.path, line=args.line, col=args.col, add_folder=args.add)
    elif args.app == "zen":
        return open_zen(args.url, new_window=args.new_window, private=args.private)

    return 0

if __name__ == "__main__":
    sys.exit(main())
