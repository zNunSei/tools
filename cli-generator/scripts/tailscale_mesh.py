#!/usr/bin/env python3
"""
tailscale_mesh.py - Private Tailscale Serve & Taildrop hub for C:\\Projetos.

Exposes local services (FreeLLMAPI on 3001 and optional --port previews) exclusively
inside the authenticated tailnet via `tailscale serve`. Public `tailscale funnel`
and sensitive Windows system ports are blocked by policy.
"""

from __future__ import annotations

import argparse
import json
import shutil
import socket
import subprocess
import sys
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SERVICES = {
    "llm": {"port": 3001, "label": "FreeLLMAPI"},
}
BLOCKED_PORTS = {22, 135, 139, 445, 3389, 5985, 5986}
DEFAULT_RECEIVE_DIR = Path.home() / "Downloads" / "Taildrop"
ENSURE_LLM_SCRIPT = Path(__file__).resolve().parents[2] / "llm-router" / "scripts" / "ensure_freellmapi.py"


def find_tailscale() -> str:
    """Locate the tailscale CLI binary."""
    found = shutil.which("tailscale")
    if found:
        return found
    fallback = Path(r"C:\Program Files\Tailscale\tailscale.exe")
    if fallback.exists():
        return str(fallback)
    raise FileNotFoundError("Tailscale CLI não encontrado no PATH nem em C:\\Program Files\\Tailscale\\tailscale.exe")


def run_tailscale(args: list[str], timeout: int = 25) -> subprocess.CompletedProcess[str]:
    """Execute a tailscale CLI command, blocking `funnel` by policy."""
    if any(str(arg).strip().lower() == "funnel" for arg in args):
        raise ValueError("tailscale funnel bloqueado pela política de segurança do ecossistema")
    cmd = [find_tailscale(), *args]
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=timeout,
    )


def get_status() -> dict:
    """Return parsed `tailscale status --json` output."""
    proc = run_tailscale(["status", "--json"])
    if proc.returncode != 0:
        err = proc.stderr.strip() or proc.stdout.strip() or f"exit {proc.returncode}"
        raise RuntimeError(f"Falha ao consultar tailscale status: {err}")
    return json.loads(proc.stdout)


def get_serve_status() -> dict:
    """Return parsed `tailscale serve status --json` output, or {} when empty."""
    proc = run_tailscale(["serve", "status", "--json"])
    raw = (proc.stdout or "").strip()
    if proc.returncode != 0 or not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def extract_funnel_active(serve_cfg: dict) -> bool:
    """Return True if any public Funnel entry is active in serve config."""
    return bool(serve_cfg.get("AllowFunnel"))


def is_local_port_open(port: int, timeout: float = 0.6) -> bool:
    """Check whether 127.0.0.1:<port> is accepting TCP connections."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def choose_scheme(status: dict, force_https: bool = False, force_http: bool = False) -> str:
    """Choose https when CertDomains are available (unless overridden)."""
    if force_https:
        return "https"
    if force_http:
        return "http"
    cert_domains = status.get("CertDomains") or []
    return "https" if cert_domains else "http"


def validate_custom_port(port: int) -> int:
    """Validate user-supplied port for `expose --port`."""
    if not (1024 <= port <= 65535):
        raise ValueError(f"Porta inválida ({port}): use um valor entre 1024 e 65535")
    if port in BLOCKED_PORTS:
        raise ValueError(f"Porta {port} bloqueada por segurança (serviço sensível do sistema)")
    return port


def resolve_send_target(status: dict, requested: str | None) -> str:
    """Resolve a Taildrop destination peer hostname from status."""
    peers = list((status.get("Peer") or {}).values())
    if requested:
        clean = requested.strip().rstrip(":")
        low = clean.lower()
        for peer in peers:
            host = str(peer.get("HostName") or "")
            dns = str(peer.get("DNSName") or "").rstrip(".")
            dns_short = dns.split(".")[0].lower() if dns else ""
            ips = [str(ip).lower() for ip in (peer.get("TailscaleIPs") or [])]
            if low in (host.lower(), dns.lower(), dns_short) or low in ips:
                return host or clean
        return clean

    if len(peers) == 1:
        return str(peers[0].get("HostName") or "")
    names = [str(p.get("HostName") or p.get("DNSName") or "?") for p in peers]
    raise ValueError(f"Especifique --to <peer>. Peers disponíveis ({len(names)}): {', '.join(names) or 'nenhum'}")


def list_taildrop_targets() -> list[str]:
    """Return available Taildrop target lines from `tailscale file cp --targets`."""
    proc = run_tailscale(["file", "cp", "--targets"])
    if proc.returncode != 0:
        return []
    return [line.strip() for line in (proc.stdout or "").splitlines() if line.strip()]


def _dns_host(status: dict) -> str:
    dns = str((status.get("Self") or {}).get("DNSName") or "").rstrip(".")
    if dns:
        return dns
    ips = (status.get("Self") or {}).get("TailscaleIPs") or []
    return str(ips[0]) if ips else "127.0.0.1"


def cmd_status(as_json: bool) -> int:
    status = get_status()
    serve_cfg = get_serve_status()
    self_info = status.get("Self") or {}
    peers = list((status.get("Peer") or {}).values())

    if as_json:
        payload = {
            "self": {
                "hostname": self_info.get("HostName"),
                "dns": _dns_host(status),
                "ips": self_info.get("TailscaleIPs") or [],
                "cert_domains": status.get("CertDomains") or [],
                "online": self_info.get("Online"),
            },
            "peers": [
                {
                    "hostname": p.get("HostName"),
                    "dns": str(p.get("DNSName") or "").rstrip("."),
                    "ips": p.get("TailscaleIPs") or [],
                    "os": p.get("OS") or "",
                    "online": bool(p.get("Online")),
                }
                for p in peers
            ],
            "local_ports": {k: is_local_port_open(v["port"]) for k, v in SERVICES.items()},
            "serve": serve_cfg,
            "funnel_active": extract_funnel_active(serve_cfg),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print(f"Nó local : {self_info.get('HostName')} ({_dns_host(status)})")
    print(f"IPs      : {', '.join(self_info.get('TailscaleIPs') or [])}")
    certs = status.get("CertDomains") or []
    print(f"HTTPS    : {'habilitado (' + ', '.join(certs) + ')' if certs else 'não habilitado (usando HTTP na tailnet)'}")
    print("\nPeers:")
    for p in peers:
        state = "online" if p.get("Online") else "offline"
        ips = ", ".join(p.get("TailscaleIPs") or [])
        os_name = p.get("OS") or "desconhecido"
        print(f"  - {p.get('HostName')} [{state}] | OS={os_name} | {ips}")
    print("\nServiços locais:")
    for key, info in SERVICES.items():
        state = "ativo" if is_local_port_open(info["port"]) else "parado"
        print(f"  - {key} ({info['label']} :{info['port']}): {state}")
    print("\nRotas tailscale serve:")
    print(json.dumps(serve_cfg, ensure_ascii=False, indent=2) if serve_cfg else "  (nenhuma)")
    if extract_funnel_active(serve_cfg):
        print("\n[ALERTA] AllowFunnel ativo na configuração do Tailscale! Desative exposição pública.")
    return 0


def cmd_expose(target: str | None, port: int | None, force_https: bool, force_http: bool, start_llm: bool) -> int:
    status = get_status()
    serve_cfg = get_serve_status()
    if extract_funnel_active(serve_cfg):
        print("[ALERTA] AllowFunnel está ativo. Considere rodar 'ecosystem net unexpose all'.", file=sys.stderr)

    scheme = choose_scheme(status, force_https=force_https, force_http=force_http)
    targets: list[tuple[str, int]] = []
    if port is not None:
        validate_custom_port(port)
        targets.append((f"porta-{port}", port))
    else:
        resolved = target or "all"
        keys = list(SERVICES.keys()) if resolved == "all" else [resolved]
        for key in keys:
            targets.append((key, SERVICES[key]["port"]))

    if any(name == "llm" for name, _ in targets) and not is_local_port_open(SERVICES["llm"]["port"]):
        if start_llm and ENSURE_LLM_SCRIPT.exists():
            subprocess.run([sys.executable, str(ENSURE_LLM_SCRIPT), "--start"], check=False)
        else:
            print("[AVISO] FreeLLMAPI está parado na porta 3001. Rode 'ecosystem server start' para responder chamadas.")

    dns_host = _dns_host(status)
    for name, tgt_port in targets:
        proc = run_tailscale(["serve", "--bg", "--yes", f"--{scheme}={tgt_port}", f"http://127.0.0.1:{tgt_port}"])
        if proc.returncode != 0:
            err = proc.stderr.strip() or proc.stdout.strip()
            print(f"Erro ao expor {name} (:{tgt_port}): {err}", file=sys.stderr)
            return 1
        suffix = "/v1" if name == "llm" else ""
        print(f"✓ {name} exposto na tailnet: {scheme}://{dns_host}:{tgt_port}{suffix}")

    print("\nAcesso restrito aos dispositivos autenticados na sua tailnet.")
    if scheme == "http":
        print("Dica: para HTTPS com certificado no navegador, habilite HTTPS Certificates em https://login.tailscale.com/admin/dns")
    return 0


def cmd_unexpose(target: str, port: int | None) -> int:
    if target == "all" and port is None:
        proc = run_tailscale(["serve", "reset"])
        if proc.returncode != 0:
            print(proc.stderr.strip() or proc.stdout.strip(), file=sys.stderr)
            return 1
        print("✓ Todas as rotas do tailscale serve foram removidas.")
        return 0

    tgt_port = validate_custom_port(port) if port is not None else SERVICES[target]["port"]
    removed = False
    for scheme in ("http", "https"):
        proc = run_tailscale(["serve", f"--{scheme}={tgt_port}", "off"])
        if proc.returncode == 0:
            removed = True
    if removed:
        print(f"✓ Rota da porta {tgt_port} removida do tailscale serve.")
        return 0
    print(f"Nenhuma rota ativa encontrada para a porta {tgt_port}.")
    return 0


def cmd_send(file_arg: str, to_peer: str | None) -> int:
    src = Path(file_arg).expanduser().resolve()
    if not src.is_file():
        print(f"Erro: arquivo não encontrado: {src}", file=sys.stderr)
        return 1

    status = get_status()
    target = resolve_send_target(status, to_peer)
    targets = list_taildrop_targets()
    if not targets or not any(target.lower() in line.lower() for line in targets):
        print(
            f"Destino '{target}' não está aceitando Taildrop no momento.\n"
            "Abra o app Tailscale no dispositivo de destino, mantenha a VPN ativa e tente novamente.",
            file=sys.stderr,
        )
        return 1

    proc = run_tailscale(["file", "cp", str(src), f"{target}:"], timeout=120)
    if proc.returncode != 0:
        print(proc.stderr.strip() or proc.stdout.strip(), file=sys.stderr)
        return 1
    print(f"✓ Enviado '{src.name}' para {target} via Taildrop.")
    return 0


def cmd_receive(dest_dir: str | None) -> int:
    out_dir = Path(dest_dir).expanduser().resolve() if dest_dir else DEFAULT_RECEIVE_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    proc = run_tailscale(["file", "get", str(out_dir)], timeout=120)
    if proc.returncode != 0:
        print(proc.stderr.strip() or proc.stdout.strip(), file=sys.stderr)
        return 1
    print(f"✓ Arquivos recebidos em: {out_dir}")
    if proc.stdout.strip():
        print(proc.stdout.strip())
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ecosystem net", description="Gerencia exposição privada (Tailscale Serve) e Taildrop.")
    sub = parser.add_subparsers(dest="action", required=True)

    p_status = sub.add_parser("status", help="Exibe nó local, peers, portas e rotas serve")
    p_status.add_argument("--json", action="store_true", dest="as_json", help="Saída em JSON")

    p_exp = sub.add_parser("expose", help="Expõe serviço local na tailnet via tailscale serve")
    p_exp.add_argument("target", nargs="?", choices=["llm", "all"], default=None)
    p_exp.add_argument("--port", type=int, default=None, help="Porta local customizada (1024-65535)")
    grp = p_exp.add_mutually_exclusive_group()
    grp.add_argument("--https", action="store_true", help="Forçar HTTPS")
    grp.add_argument("--http", action="store_true", help="Forçar HTTP")
    p_exp.add_argument("--start-llm", action="store_true", help="Iniciar FreeLLMAPI se estiver parado")

    p_unexp = sub.add_parser("unexpose", help="Remove rotas do tailscale serve")
    p_unexp.add_argument("target", nargs="?", choices=["llm", "all"], default="all")
    p_unexp.add_argument("--port", type=int, default=None, help="Porta customizada para remover")

    p_send = sub.add_parser("send", help="Envia arquivo via Taildrop")
    p_send.add_argument("file", help="Caminho do arquivo")
    p_send.add_argument("--to", default=None, help="Hostname ou IP do peer de destino")

    p_recv = sub.add_parser("receive", help="Recebe arquivos pendentes do Taildrop")
    p_recv.add_argument("--dir", default=None, help=f"Pasta destino (padrão: {DEFAULT_RECEIVE_DIR})")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.action == "status":
            return cmd_status(args.as_json)
        if args.action == "expose":
            return cmd_expose(args.target, args.port, args.https, args.http, args.start_llm)
        if args.action == "unexpose":
            return cmd_unexpose(args.target, args.port)
        if args.action == "send":
            return cmd_send(args.file, args.to)
        if args.action == "receive":
            return cmd_receive(args.dir)
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
