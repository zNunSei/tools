"""Helper CLI to call the local FreeLLMAPI router (/v1/chat/completions).

Enhanced with Headroom (SmartCrusher/CCR) + OmniRoute-inspired RTK + Caveman
prompt compression and multi-strategy model combos to maximize free token savings.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# Headroom Fast & Safe Defaults
os.environ.setdefault("HEADROOM_TIKTOKEN_LOAD_TIMEOUT_SECONDS", "0.2")
os.environ.setdefault("HEADROOM_DETECT_BACKEND", "pure_python")
os.environ.setdefault("HEADROOM_TELEMETRY", "off")
os.environ.setdefault("HEADROOM_BEACON", "off")
os.environ.setdefault("HEADROOM_OFFLINE", "1")

# Attempt importing Headroom
try:
    from headroom import compress as headroom_compress
    HEADROOM_AVAILABLE = True
except Exception:
    HEADROOM_AVAILABLE = False

_TOOLS_FREELLMAPI = Path(r"C:\Projetos\tools\freellmapi")
FREELLMAPI_DIR = _TOOLS_FREELLMAPI if _TOOLS_FREELLMAPI.exists() else Path(r"C:\Projetos\agent-toolkit\FreeLLMAPI")
ENV_FILE = FREELLMAPI_DIR / ".env"
NODE_EXE = FREELLMAPI_DIR / ".tools" / "node" / "node.exe"
SERVER_ENTRY = FREELLMAPI_DIR / "server" / "dist" / "index.js"
PID_FILE = FREELLMAPI_DIR / ".freellmapi.pid"
DEFAULT_PORT = 3001
HEADROOM_PROXY_PORT = 8787

# --- Headroom Context Compression Engine ---

ANTI_SLOP_SYSTEM_PROMPT = (
    "DIRETRIZ DE REDAÇÃO HUMANA (Wikipédia Anti-Slop): "
    "Escreva de forma natural, direta e factual. "
    "Proibido usar vocabulário de IA: 'crucial', 'divisor de águas', 'tapeçaria', 'farol de', 'testemunho de', "
    "'cenário dinâmico', 'ecossistema em constante evolução', 'lapidar', 'resiliência', 'multifacetado', 'delve', 'pivotal', 'tapestry'. "
    "Nunca evite verbos de ligação: use diretamente 'é', 'são', 'foi', 'tem' (nunca 'serve como' ou 'atua como'). "
    "Nunca use paralelismos negativos ('não apenas X, mas também Y'). Sem agrupamentos artificiais em tríades. "
    "Sem conclusões mornas de 'apesar dos desafios, o futuro...'. Sem introduções servis ('certamente!') ou disclaimers ('vale ressaltar que'). "
    "Em português, nunca use Title Case em títulos (use Sentence case). Vá direto aos fatos."
)

def headroom_compress_text(text: str, model: str = "gpt-4o", role: str = "tool") -> tuple[str, float, int]:
    """Applies Headroom context compression (SmartCrusher, log trimmer, AST slicing)."""
    if not HEADROOM_AVAILABLE or len(text.strip()) < 80:
        return text, 0.0, 0

    try:
        msgs = [
            {"role": "user", "content": "Context:"},
            {"role": role, "tool_call_id": "c0", "content": text}
        ]
        result = headroom_compress(msgs, model=model)
        compressed_text = result.messages[1].get("content", text)
        tokens_saved = getattr(result, "tokens_saved", 0)
        orig_len = len(text)
        new_len = len(compressed_text)
        pct_saved = max(0.0, ((orig_len - new_len) / orig_len) * 100) if orig_len else 0.0
        return compressed_text, pct_saved, tokens_saved
    except Exception:
        # Fail open: never break the call if Headroom encounters an edge case
        return text, 0.0, 0


# --- OmniRoute-Inspired Compression Engines (RTK + Caveman) ---

ANSI_ESCAPE_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")

FILLER_PHRASES = [
    r"\bpor favor,?\s*",
    r"\bvocê poderia\s*",
    r"\bseria possível\s*",
    r"\bcomo um modelo de ia\s*",
    r"\btenha em mente que\s*",
    r"\bplease note that\s*",
    r"\bin order to\s*",
    r"\bas an ai model,?\s*",
    r"\bi would like you to\s*",
    r"\bcould you please\s*",
    r"\bkindly\s*",
]
FILLER_RE = re.compile("|".join(FILLER_PHRASES), re.IGNORECASE)


def rtk_compress_text(text: str) -> str:
    """RTK Engine: Clean ANSI codes, collapse repetitive lines, head/tail long logs."""
    # 1. Strip ANSI escape codes
    cleaned = ANSI_ESCAPE_RE.sub("", text)

    # 2. Whitespace hygiene (strip trailing whitespace per line, collapse extra blank lines)
    lines = [line.rstrip() for line in cleaned.splitlines()]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

    # 3. Log truncation: if long machine output (>130 lines), keep head 35 + tail 75
    split_lines = cleaned.splitlines()
    if len(split_lines) > 130:
        head = split_lines[:35]
        tail = split_lines[-75:]
        omitted = len(split_lines) - len(head) - len(tail)
        cleaned = "\n".join(head + [f"\n[... OmniRoute/RTK: truncated {omitted} lines of repetitive logs ...]\n"] + tail)

    return cleaned


def caveman_compress_prompt(text: str) -> str:
    """Caveman Engine: Condense conversational filler while keeping code blocks intact."""
    parts = re.split(r"(```[\s\S]*?```)", text)
    processed = []
    for i, part in enumerate(parts):
        if i % 2 == 1:  # Code block: leave 100% byte-perfect untouched
            processed.append(part)
        else:
            # Prose: strip filler phrases and excess spaces
            c = FILLER_RE.sub("", part)
            c = re.sub(r"[ \t]+", " ", c)
            processed.append(c)
    return "".join(processed).strip()


def apply_compression(text: str, mode: str, model: str = "gpt-4o", role: str = "tool") -> tuple[str, float, int]:
    """Applies Headroom, RTK, Caveman, or Stacked compression.
    
    Returns (compressed_text, pct_chars_saved, tokens_saved).
    """
    orig_len = len(text)
    if orig_len == 0 or mode in ("off", "none"):
        return text, 0.0, 0

    result = text
    tokens_saved = 0

    # 1. Stage 1: Headroom (SmartCrusher, AST, CCR, log parsing)
    if mode in ("headroom", "stacked", "aggressive"):
        result, _, tokens_saved = headroom_compress_text(result, model=model, role=role)

    # 2. Stage 2: RTK (ANSI and whitespace hygiene)
    if mode in ("rtk", "standard", "stacked"):
        result = rtk_compress_text(result)

    # 3. Stage 3: Caveman (Conversational filler cleanup)
    if mode in ("caveman", "aggressive", "stacked"):
        result = caveman_compress_prompt(result)

    new_len = len(result)
    pct_saved = max(0.0, ((orig_len - new_len) / orig_len) * 100) if orig_len else 0.0
    return result, pct_saved, tokens_saved


# --- Environment & Server Management ---

def load_env_value(key: str) -> str | None:
    if val := os.environ.get(key):
        return val.strip()
    if ENV_FILE.exists():
        for raw_line in ENV_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == key:
                return v.strip().strip('"').strip("'")
    return None


def is_port_open(host: str, port: int) -> bool:
    for target in [host, "localhost", "127.0.0.1", "::1"]:
        try:
            with socket.create_connection((target, port), timeout=0.8):
                return True
        except OSError:
            pass
    return False


def get_pids_on_port(port: int) -> set[int]:
    """Finds PIDs listening on the specified TCP port on Windows."""
    pids: set[int] = set()
    try:
        out = subprocess.check_output("netstat -ano -p tcp", shell=True).decode(errors="ignore")
        for line in out.splitlines():
            if f":{port}" in line and "LISTENING" in line:
                parts = line.strip().split()
                if len(parts) >= 5:
                    try:
                        pids.add(int(parts[-1]))
                    except ValueError:
                        pass
    except Exception:
        pass
    return pids


def stop_server(port: int = DEFAULT_PORT) -> bool:
    """Stops the FreeLLMAPI server cleanly by PID file and listening port."""
    stopped = False

    # 1. Kill by PID file if recorded
    if PID_FILE.exists():
        try:
            pid_str = PID_FILE.read_text(encoding="utf-8").strip()
            if pid_str:
                pid = int(pid_str)
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
                stopped = True
        except Exception:
            pass
        finally:
            try:
                PID_FILE.unlink(missing_ok=True)
            except Exception:
                pass

    # 2. Kill any lingering process listening on the port
    for pid in get_pids_on_port(port):
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
            stopped = True
        except Exception:
            pass

    time.sleep(0.5)
    return stopped


def ensure_server_running(port: int) -> None:
    if is_port_open("127.0.0.1", port):
        return
    if not NODE_EXE.exists() or not SERVER_ENTRY.exists():
        raise RuntimeError(
            f"FreeLLMAPI build not found at {SERVER_ENTRY}. Run npm run build first."
        )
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

    for _ in range(20):
        time.sleep(0.5)
        if is_port_open("127.0.0.1", port):
            return
    raise RuntimeError(f"FreeLLMAPI server did not start on port {port} within 10s.")


# --- Model Combo Normalization ---

MODEL_ALIASES = {
    "fast": "auto:fast",
    "smart": "auto:smart",
    "coding": "auto:smart",
    "balanced": "auto",
}


def call_chat(
    base_url: str,
    api_key: str,
    model: str,
    prompt: str,
    system_prompt: str | None,
    compress_header: str,
    timeout: int,
) -> tuple[dict, str | None, str | None]:
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    payload = json.dumps({"model": model, "messages": messages}).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    if compress_header and compress_header != "off":
        headers["X-FreeLLM-Compress"] = compress_header

    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=payload,
        method="POST",
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        routed_via = resp.headers.get("x-routed-via")
        server_compress = resp.headers.get("x-freellm-compress")
        body = json.loads(resp.read().decode("utf-8"))
        return body, routed_via, server_compress


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Call local FreeLLMAPI router with Headroom + OmniRoute (RTK+Caveman) stacked compression"
    )
    parser.add_argument("--stop", "--shutdown", action="store_true", help="Stop FreeLLMAPI server and clean up processes")
    parser.add_argument("--status", action="store_true", help="Check if FreeLLMAPI server is currently running")
    parser.add_argument(
        "--close-after",
        "--auto-close",
        action="store_true",
        help="Automatically stop FreeLLMAPI server immediately after completing the request",
    )
    parser.add_argument(
        "--model",
        default="auto:smart",
        help="Model or combo strategy (auto, auto:fast, auto:smart, fast, smart, coding, fusion, or model ID)",
    )
    parser.add_argument("--prompt", default=None, help="User prompt (required unless --stop or --status is passed)")
    parser.add_argument("--system", default=None, help="Optional system prompt")
    parser.add_argument("--file", default=None, help="Optional file path to append as context")
    parser.add_argument(
        "--compress",
        default="stacked",
        choices=["stacked", "headroom", "rtk", "caveman", "standard", "aggressive", "off"],
        help="Compression mode: stacked (Headroom+RTK+Caveman), headroom, rtk, caveman, off (default: stacked)",
    )
    parser.add_argument("--timeout", type=int, default=120, help="Request timeout in seconds")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output JSON metadata + text")
    parser.add_argument(
        "--via-headroom-proxy",
        action="store_true",
        help="Route request through the Headroom HTTP reverse proxy on port 8787",
    )
    parser.add_argument(
        "--no-anti-slop",
        action="store_true",
        help="Disable automatic human-writer anti-slop guidelines in system prompt",
    )
    args = parser.parse_args()

    # Determine target port
    port_str = load_env_value("PORT") or str(DEFAULT_PORT)
    port = int(port_str)

    if args.stop:
        was_running = is_port_open("127.0.0.1", port)
        stop_server(port)
        if was_running:
            print(f"FreeLLMAPI server on port {port} stopped successfully.")
        else:
            print(f"FreeLLMAPI server was not running (port {port} is free).")
        return 0

    if args.status:
        running = is_port_open("127.0.0.1", port)
        pids = get_pids_on_port(port)
        if running:
            print(f"FreeLLMAPI server is RUNNING on http://127.0.0.1:{port} (PID: {list(pids) if pids else 'unknown'})")
        else:
            print(f"FreeLLMAPI server is STOPPED (port {port} is free)")
        return 0

    if not args.prompt:
        parser.error("--prompt is required unless --stop or --status is used")

    ensure_server_running(port)

    api_key = load_env_value("FREELLMAPI_API_KEY")
    if not api_key:
        print(
            "ERROR: FREELLMAPI_API_KEY is not set. Open http://localhost:3001, "
            "add your provider keys, copy the Unified API Key, and add "
            "FREELLMAPI_API_KEY=freellmapi-... to C:\\Projetos\\skills\\FreeLLMAPI\\.env",
            file=sys.stderr,
        )
        if args.close_after:
            stop_server(port)
        return 2

    target_model = MODEL_ALIASES.get(args.model.lower(), args.model)
    total_tokens_saved = 0

    try:
        # Assemble context
        full_prompt = args.prompt
        if args.file:
            file_path = Path(args.file)
            if file_path.exists():
                file_text = file_path.read_text(encoding="utf-8", errors="replace")
                # Apply Headroom + RTK to file content
                compressed_file_text, _, f_tokens = apply_compression(
                    file_text, args.compress, model=target_model, role="tool"
                )
                total_tokens_saved += f_tokens
                full_prompt = f"{full_prompt}\n\n--- File: {args.file} ---\n{compressed_file_text}"

        # Apply client-side Headroom + RTK + Caveman compression
        compressed_prompt, saved_pct, p_tokens = apply_compression(
            full_prompt, args.compress, model=target_model, role="user"
        )
        total_tokens_saved += p_tokens

        # Check routing target
        if args.via_headroom_proxy and is_port_open("127.0.0.1", HEADROOM_PROXY_PORT):
            target_base_url = f"http://127.0.0.1:{HEADROOM_PROXY_PORT}/v1"
        else:
            target_base_url = f"http://127.0.0.1:{port}/v1"

        # Prepare anti-slop system prompt
        final_system = args.system
        if not args.no_anti_slop:
            if final_system:
                final_system = f"{ANTI_SLOP_SYSTEM_PROMPT}\n\n{final_system}"
            else:
                final_system = ANTI_SLOP_SYSTEM_PROMPT

        try:
            body, routed_via, server_compress = call_chat(
                target_base_url,
                api_key,
                target_model,
                compressed_prompt,
                final_system,
                compress_header="standard" if args.compress != "off" else "off",
                timeout=args.timeout,
            )
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            print(f"HTTP {exc.code}: {err_body}", file=sys.stderr)
            return 1
        except Exception as exc:
            print(f"Request failed: {exc}", file=sys.stderr)
            return 1

        content = body.get("choices", [{}])[0].get("message", {}).get("content", "")
        usage = body.get("usage", {})

        if args.as_json:
            out = {
                "routed_via": routed_via,
                "compression": {
                    "mode": args.compress,
                    "headroom_active": HEADROOM_AVAILABLE,
                    "headroom_tokens_saved": total_tokens_saved,
                    "local_chars_saved_pct": round(saved_pct, 1),
                    "server_header": server_compress,
                },
                "usage": usage,
                "content": content,
            }
            print(json.dumps(out, ensure_ascii=False, indent=2))
        else:
            meta_parts = []
            if routed_via:
                meta_parts.append(f"routed: {routed_via}")
            if HEADROOM_AVAILABLE and total_tokens_saved > 0:
                meta_parts.append(f"headroom-saved: {total_tokens_saved} tokens")
            if saved_pct > 0:
                meta_parts.append(f"compression: -{saved_pct:.1f}% chars")
            if server_compress:
                meta_parts.append(f"server-compress: {server_compress}")
            if meta_parts:
                print(f"[{' | '.join(meta_parts)}]")
            print(content)

        return 0
    finally:
        if args.close_after:
            stop_server(port)


if __name__ == "__main__":
    raise SystemExit(main())
