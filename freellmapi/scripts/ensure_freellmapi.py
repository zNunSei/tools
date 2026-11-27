#!/usr/bin/env python3
"""
ensure_freellmapi.py - Zero-Latency Auto-Start & Health Check for FreeLLMAPI.
Ensures port 3001 is listening and responsive before agent execution.
Starts FreeLLMAPI as a completely detached background process on Windows
to eliminate '1 task remaining' hangs.

Usage:
    python ensure_freellmapi.py [--status] [--stop]
"""

import sys
import time
import socket
import argparse
import subprocess
from pathlib import Path

_TOOLS_FREELLMAPI = Path(r"C:\Projetos\tools\freellmapi")
FREELLMAPI_DIR = _TOOLS_FREELLMAPI if _TOOLS_FREELLMAPI.exists() else Path(r"C:\Projetos\agent-toolkit\FreeLLMAPI")
NODE_EXE = FREELLMAPI_DIR / ".tools" / "node" / "node.exe"
if not NODE_EXE.exists():
    import shutil
    sys_node = shutil.which("node")
    if sys_node:
        NODE_EXE = Path(sys_node)

SERVER_ENTRY = FREELLMAPI_DIR / "server" / "dist" / "index.js"
PID_FILE = FREELLMAPI_DIR / ".freellmapi.pid"
PORT = 3001

def is_port_open(port: int = PORT, timeout: float = 0.8) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False

def start_server() -> bool:
    if is_port_open(PORT):
        return True

    if not NODE_EXE.exists() or not SERVER_ENTRY.exists():
        print(f"Erro: Node ou build do FreeLLMAPI não encontrado em {SERVER_ENTRY}", file=sys.stderr)
        return False

    creation_flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
        subprocess, "CREATE_NO_WINDOW", 0
    )

    proc = subprocess.Popen(
        [str(NODE_EXE), str(SERVER_ENTRY)],
        cwd=str(FREELLMAPI_DIR),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creation_flags,
    )

    try:
        PID_FILE.write_text(str(proc.pid), encoding="utf-8")
    except Exception:
        pass

    # Wait up to 12 seconds for port to open
    for _ in range(24):
        time.sleep(0.5)
        if is_port_open(PORT):
            return True

    return is_port_open(PORT)

def main():
    parser = argparse.ArgumentParser(description="Ensure FreeLLMAPI is running on port 3001.")
    parser.add_argument("--status", action="store_true", help="Check status without starting.")
    parser.add_argument("--start", action="store_true", help="Start server if not running.")
    parser.add_argument("--stop", action="store_true", help="Stop server.")
    args = parser.parse_args()

    if args.status:
        if is_port_open(PORT):
            print(f"✓ FreeLLMAPI ativo e respondendo em http://127.0.0.1:{PORT}")
            return 0
        else:
            print(f"✗ FreeLLMAPI offline (porta {PORT} livre)")
            return 1

    if args.stop:
        if PID_FILE.exists():
            try:
                pid = int(PID_FILE.read_text(encoding="utf-8").strip())
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
                PID_FILE.unlink(missing_ok=True)
            except Exception:
                pass
        print("FreeLLMAPI parado.")
        return 0

    if is_port_open(PORT):
        print(f"✓ FreeLLMAPI já está em execução (http://127.0.0.1:{PORT}).")
        return 0

    print("Inicializando FreeLLMAPI em segundo plano (processo desanexado)...")
    ok = start_server()
    if ok:
        print(f"✓ FreeLLMAPI iniciado com sucesso na porta {PORT}.")
        return 0
    else:
        print(f"✗ Falha ao iniciar FreeLLMAPI na porta {PORT}.", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
