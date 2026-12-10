#!/usr/bin/env python3
"""
ArtCraft Fast-Path CLI Bridge
Unified CLI access to ArtCraft native binaries (cadcraft-cli, deckcraft-cli,
gridcraft-cli, pdfcraft-cli, wordcraft-cli) for high-performance automation.
"""

import sys
import os
import json
import subprocess
import argparse
from pathlib import Path

TOOLS_BIN = Path(r"C:\Agentes\tools\bin")
ARTCRAFT_BASE = Path(r"C:\Program Files\ArtCraft")

APPS = {
    "cad": TOOLS_BIN / "cadcraft" / "cadcraft-0.20.1-windows-x64-portable" / "cadcraft-cli.exe",
    "deck": TOOLS_BIN / "deckcraft" / "deckcraft-0.18.1-windows-x64-portable" / "deckcraft-cli.exe",
    "grid": TOOLS_BIN / "gridcraft" / "gridcraft-0.19.1-windows-x64-portable" / "gridcraft-cli.exe",
    "pdf": TOOLS_BIN / "pdfcraft" / "pdfcraft-0.22.0-windows-x64-portable" / "pdfcraft-cli.exe",
    "word": TOOLS_BIN / "wordcraft" / "wordcraft-0.18.1-windows-x64-portable" / "wordcraft-cli.exe",
    "photo": TOOLS_BIN / "photocraft" / "photocraft-cli.exe",
}

def get_binary(app_name: str) -> Path:
    norm_name = app_name.lower().replace("-cli", "").replace("craft", "")
    if norm_name in APPS and APPS[norm_name].exists():
        return APPS[norm_name]
    
    # Busca dinâmica em C:\Agentes\tools\bin
    if TOOLS_BIN.exists():
        matches = list(TOOLS_BIN.rglob(f"*{norm_name}*cli.exe"))
        if matches:
            return matches[0]

    # Fallback C:\Program Files\ArtCraft
    matches = list(ARTCRAFT_BASE.rglob(f"*{norm_name}*cli.exe")) if ARTCRAFT_BASE.exists() else []
    if matches:
        return matches[0]

    raise FileNotFoundError(f"ArtCraft tool '{app_name}' not found. Available: {list(APPS.keys())}")

def run_artcraft(app: str, args: list, capture_json: bool = False) -> int:
    try:
        bin_path = get_binary(app)
    except Exception as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 1

    cmd = [str(bin_path)] + args
    try:
        if capture_json:
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
            output = proc.stdout.strip()
            err = proc.stderr.strip()
            
            # Try parsing as JSON
            try:
                data = json.loads(output)
                print(json.dumps(data, indent=2, ensure_ascii=False))
            except Exception:
                # Print raw if not JSON
                if output:
                    print(output)
                if err:
                    print(f"[STDERR]\n{err}", file=sys.stderr)
            return proc.returncode
        else:
            proc = subprocess.run(cmd)
            return proc.returncode
    except Exception as e:
        print(f"[EXEC ERROR] Failed to run {cmd}: {e}", file=sys.stderr)
        return 1

def main():
    parser = argparse.ArgumentParser(
        description="ArtCraft Native Fast-Path CLI Bridge (CAD, Deck, Grid, PDF, Word)",
        add_help=False
    )
    parser.add_argument("app", nargs="?", choices=list(APPS.keys()) + ["list", "status"], help="ArtCraft app name")
    parser.add_argument("--json", action="store_true", help="Format and pretty-print JSON output if available")
    
    # We parse known args to allow passing arbitrary subcommands directly to the binary
    known, remaining = parser.parse_known_args()

    if not known.app or known.app in ("list", "status"):
        print("ArtCraft Installed Tools Status:")
        for name, path in APPS.items():
            status = "INSTALLED" if path.exists() else "MISSING"
            print(f"  - {name.ljust(6)} : [{status}] {path}")
        print("\nUsage:")
        print("  python artcraft_bridge.py <cad|deck|grid|pdf|word> [subcommand] [args...] [--json]")
        print("Examples:")
        print("  python artcraft_bridge.py pdf info sample.pdf --json")
        print("  python artcraft_bridge.py cad convert drawing.dwg output.dxf")
        print("  python artcraft_bridge.py grid info budget.xlsx")
        print("  python artcraft_bridge.py word convert doc.docx out.pdf")
        return 0

    return run_artcraft(known.app, remaining, capture_json=known.json)

if __name__ == "__main__":
    sys.exit(main())
