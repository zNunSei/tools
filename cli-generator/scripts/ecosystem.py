#!/usr/bin/env python3
"""
ecosystem.py - Unified CLI Operations Hub for the Antigravity Agent Ecosystem.
Provides single-command access to all key tools and workflows.

Commands:
    ecosystem audit [--verbose]     -> Run MetaHarness readiness scorecard (0-100)
    ecosystem distill               -> Distill problem/solution into bank-memory (ReasoningBank)
    ecosystem lint <target>         -> Check text/markdown for AI slop (human-writer)
    ecosystem drift [--repo <p>]    -> Verify subagent changes against scope & bloat
    ecosystem review [--staged]     -> Adversarial review gate (Octopus/Karpathy/Superpowers)
    ecosystem commit                -> Generate clean conventional commit via FreeLLMAPI
    ecosystem sync                  -> Backup bank-memory knowledge graph to GitHub
    ecosystem stats [--tokens|--sccache]  -> Show usage/timing stats or scache cache stats
    ecosystem server [start|stop]   -> Manage local FreeLLMAPI server lifecycle
    ecosystem index-memory          -> Generate/query L0/L1/L2 bank-memory indexes
    ecosystem recall <query>        -> Ranked BM25 + recency + usage recall
    ecosystem ratchet [--repo <p>]  -> Enforce non-regression quality baseline
    ecosystem docs [cmd]            -> Query versioned library docs (Context7 CLI)
    ecosystem scholar [cmd]         -> Search papers & verify citations (OpenAlex/arXiv/Crossref)
    ecosystem cockpit [--open]      -> Build self-contained read-only monitoring cockpit HTML
    ecosystem impact [--repo <p>]   -> Map git diff blast radius via codebase-memory-mcp CLI
    ecosystem trace <sym> [--repo]  -> Trace call/data/infra path via codebase-memory-mcp CLI
"""

import json
import os
import socket
import sqlite3
import sys
import argparse
import subprocess
import urllib.request
from pathlib import Path

SKILLS_DIR = Path(r"C:\Agentes\agent-toolkit")

SCRIPT_AUDIT = SKILLS_DIR / "skill-security" / "scripts" / "audit_readiness.py"
SCRIPT_DISTILL = SKILLS_DIR / "memory-engine" / "scripts" / "distill_trajectory.py"
SCRIPT_INDEX_MEM = SKILLS_DIR / "memory-engine" / "scripts" / "index_memory_tiers.py"
SCRIPT_SEMANTIC_MEM = SKILLS_DIR / "memory-engine" / "scripts" / "semantic_recall.py"
SCRIPT_LINT = SKILLS_DIR / "human-writer" / "scripts" / "check_ai_slop.py"
SCRIPT_DRIFT = SKILLS_DIR / "code-minimalist" / "scripts" / "verify_subagent_drift.py"
SCRIPT_REVIEW = SKILLS_DIR / "code-minimalist" / "scripts" / "adversarial_review.py"
SCRIPT_COUNCIL = SKILLS_DIR / "code-minimalist" / "scripts" / "council_deliberate.py"
SCRIPT_RATCHET = SKILLS_DIR / "code-minimalist" / "scripts" / "quality_ratchet.py"
SCRIPT_EVALS = SKILLS_DIR / "skill-security" / "scripts" / "run_skill_evals.py"
SCRIPT_COMMIT = SKILLS_DIR / "git-hygiene" / "scripts" / "smart_commit.py"
SCRIPT_SYNC = Path(r"C:\Agentes\bank-memory\sync_memory.py")
SCRIPT_SERVER = SKILLS_DIR / "llm-router" / "scripts" / "ensure_freellmapi.py"
SCRIPT_AGENT = SKILLS_DIR / "llm-router" / "scripts" / "sdk_agent.py"
SCRIPT_DOCS = SKILLS_DIR / "plugins" / "web-extractor" / "skills" / "web-extractor" / "scripts" / "context7_cli.py"
SCRIPT_SCHOLAR = SKILLS_DIR / "plugins" / "deep-research" / "skills" / "deep-research" / "scripts" / "scholar_cli.py"
SCRIPT_TEAM = SKILLS_DIR / "llm-router" / "scripts" / "team_orchestrator.py"
SCRIPT_QUICK_AUDIT = SKILLS_DIR / "scripts" / "audit_ecosystem.py"
SCRIPT_OBSIDIAN_GRAPH = SKILLS_DIR / "scripts" / "generate_obsidian_graph.py"
SCRIPT_CURATE = SKILLS_DIR / "memory-engine" / "scripts" / "curate_skills.py"
SCRIPT_COCKPIT = Path(__file__).resolve().parent / "build_cockpit.py"
SCRIPT_GRAPHIFY_RUNNER = SKILLS_DIR / "plugins" / "dev-suite" / "themes" / "dev-arquitetura" / "skills" / "code-graph" / "scripts" / "graphify_runner.py"
BIN_CBM = Path(r"C:\Agentes\tools\bin\codebase-memory-mcp.exe")


def _reindex_cbm_projects() -> int:
    if not BIN_CBM.is_file():
        print(f"[WARN] codebase-memory-mcp não encontrado em {BIN_CBM}", file=sys.stderr)
        return 0
    proc = subprocess.run(
        [str(BIN_CBM), "cli", "--quiet", "list_projects", "--format", "json"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return proc.returncode
    projects = json.loads(proc.stdout).get("projects", [])
    rc_all = 0
    for proj in projects:
        root = proj.get("root_path", "")
        if not root or not Path(root).is_dir():
            continue
        print(f"  [code-graph] Reindexando (--mode moderate): {root}")
        r = subprocess.run(
            [str(BIN_CBM), "cli", "--quiet", "index_repository", "--repo-path", root, "--mode", "moderate"],
            check=False,
        )
        if r.returncode != 0:
            rc_all = r.returncode
    return rc_all


def _resolve_cbm_project(repo_path: Path, reindex: bool = False) -> tuple[str | None, int]:
    if not BIN_CBM.is_file():
        print(f"Erro: binário não encontrado em {BIN_CBM}", file=sys.stderr)
        return None, 1
    target_norm = str(repo_path.resolve()).replace("\\", "/").rstrip("/").lower()
    proc = subprocess.run(
        [str(BIN_CBM), "cli", "--quiet", "list_projects", "--format", "json"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        try:
            for proj in json.loads(proc.stdout).get("projects", []):
                if proj.get("root_path", "").replace("\\", "/").rstrip("/").lower() == target_norm:
                    if reindex:
                        subprocess.run(
                            [str(BIN_CBM), "cli", "--quiet", "index_repository", "--repo-path", str(repo_path.resolve())],
                            check=False,
                        )
                    return proj["name"], 0
        except json.JSONDecodeError:
            pass
    idx = subprocess.run(
        [str(BIN_CBM), "cli", "--quiet", "index_repository", "--repo-path", str(repo_path.resolve())],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if idx.returncode != 0:
        print(idx.stderr or idx.stdout, file=sys.stderr)
        return None, idx.returncode
    try:
        return json.loads(idx.stdout).get("project"), 0
    except json.JSONDecodeError:
        return None, 1

def _probe_http(url: str, timeout: float = 1.5) -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return (200 <= resp.status < 400), f"HTTP {resp.status}"
    except Exception as exc:
        return False, str(exc)[:80]


def _probe_tcp(host: str, port: int, timeout: float = 1.0) -> tuple[bool, str]:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True, f"{host}:{port} aberto"
    except OSError as exc:
        return False, str(exc)[:80]


def _check_sqlite(db_path: Path) -> tuple[str, str]:
    if not db_path.exists():
        return "warn", "ausente"
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=2.0)
        try:
            row = con.execute("PRAGMA quick_check").fetchone()
            ok = bool(row and row[0] == "ok")
            return ("ok" if ok else "fail"), (row[0] if row else "erro")
        finally:
            con.close()
    except sqlite3.Error as exc:
        return "fail", str(exc)[:80]


def run_doctor(as_json: bool = False) -> int:
    """Check live runtime health: ports, SQLite DBs, hooks, and SOPS/Age keys."""
    checks: list[dict[str, str]] = []

    ok_llm, det_llm = _probe_http("http://127.0.0.1:3001/health")
    if not ok_llm:
        ok_llm, det_llm = _probe_http("http://127.0.0.1:3001/v1/models")
    checks.append({"name": "FreeLLMAPI (:3001)", "status": "ok" if ok_llm else "warn", "detail": det_llm})

    ok_agx, det_agx = _probe_tcp("127.0.0.1", 18080)
    checks.append({"name": "agx (:18080)", "status": "ok" if ok_agx else "warn", "detail": det_agx})

    ok_oll, det_oll = _probe_http("http://127.0.0.1:11434/api/tags")
    checks.append({"name": "Ollama (:11434)", "status": "ok" if ok_oll else "warn", "detail": det_oll})

    for label, dbp in (
        ("tokens.db", Path(r"C:\Agentes\monitoring\token-tracker\tokens.db")),
        ("team_state.db", Path(r"C:\Agentes\monitoring\orchestrator\team_state.db")),
        ("semantic.db", Path(r"C:\Agentes\monitoring\memory-index\semantic.db")),
        ("freeapi.db", Path(r"C:\Agentes\tools\freellmapi\server\data\freeapi.db")),
    ):
        st, det = _check_sqlite(dbp)
        checks.append({"name": f"SQLite {label}", "status": st, "detail": det})

    hooks_ok = (Path.home() / ".gemini" / "config" / "hooks.json").is_file() or (SKILLS_DIR / ".agents" / "hooks.json").is_file()
    sops_ok = (SKILLS_DIR / ".sops.yaml").is_file()
    age_candidates = [
        Path(os.environ.get("SOPS_AGE_KEY_FILE", "")) if os.environ.get("SOPS_AGE_KEY_FILE") else None,
        Path.home() / ".config" / "sops" / "age" / "keys.txt",
        Path(os.environ.get("APPDATA", "")) / "sops" / "age" / "keys.txt" if os.environ.get("APPDATA") else None,
    ]
    age_ok = bool(os.environ.get("SOPS_AGE_KEY")) or any(p and p.is_file() for p in age_candidates)
    checks.append({"name": "Hooks (.agents/hooks.json)", "status": "ok" if hooks_ok else "fail", "detail": "presente" if hooks_ok else "ausente"})
    checks.append({"name": "SOPS + Age", "status": "ok" if (sops_ok and age_ok) else "warn", "detail": f"sops={sops_ok}, age_key={age_ok}"})
    checks.append({
        "name": "codebase-memory-mcp (CLI)",
        "status": "ok" if BIN_CBM.is_file() else "warn",
        "detail": str(BIN_CBM) if BIN_CBM.is_file() else "ausente (rode setup-tools.ps1)",
    })

    has_fail = any(c["status"] == "fail" for c in checks)
    if as_json:
        print(json.dumps({"ok": not has_fail, "checks": checks}, indent=2, ensure_ascii=False))
    else:
        for c in checks:
            tag = {"ok": "[OK]  ", "warn": "[WARN]", "fail": "[FAIL]"}[c["status"]]
            print(f"{tag} {c['name']:<28} {c['detail']}")
    return 1 if has_fail else 0


def run_py(script_path: Path, args: list[str]) -> int:
    if not script_path.exists():
        print(f"Erro: Script não encontrado em {script_path}", file=sys.stderr)
        return 1
    cmd = [sys.executable, str(script_path)] + args
    proc = subprocess.run(cmd, check=False)
    return proc.returncode

def main():
    parser = argparse.ArgumentParser(
        prog="ecosystem",
        description="Unified Operations Hub for Antigravity & Skills Monorepo."
    )
    subparsers = parser.add_subparsers(dest="subcommand", help="Disponíveis:")

    # 1. audit
    p_audit = subparsers.add_parser("audit", help="Auditar prontidão do ecossistema de agentes (0-100)")
    p_audit.add_argument("--verbose", "-v", action="store_true", help="Exibir detalhes de cada verificação")
    p_audit.add_argument("--json", action="store_true", help="Saída em formato JSON")

    # 2. distill
    p_distill = subparsers.add_parser("distill", help="Destilar heurística de raciocínio no bank-memory")
    p_distill.add_argument("--task", "-t", default="", help="Descrição do problema")
    p_distill.add_argument("--solution", "-s", default="", help="Solução que funcionou")
    p_distill.add_argument("--correction", "-c", default="", help="Correção direta do usuário para regra permanente (modo Reflexio)")
    p_distill.add_argument("--title", default="trajetoria", help="Slug ou título do registro")
    p_distill.add_argument("--model", default="fast", help="Modelo router (fast/smart)")
    p_distill.add_argument("--type", dest="mem_type", choices=["decision", "error", "pattern", "learning"], default=None, help="Tipo explícito")
    p_distill.add_argument("--tags", default="", help="Tags separadas por vírgula")
    p_distill.add_argument("--causes", action="append", default=[], help="Causa relacionada (repetível)")
    p_distill.add_argument("--related", action="append", default=[], help="Nota relacionada (repetível)")
    p_distill.add_argument("--no-llm", action="store_true", help="Formatar localmente sem chamar FreeLLMAPI")
    p_distill.add_argument("--force", action="store_true", help="Gravar mesmo se content_hash já existir")

    # 3. lint
    p_lint = subparsers.add_parser("lint", help="Verificar texto/markdown com o linter anti-slop")
    p_lint.add_argument("target", help="Arquivo .md, .txt, .docx ou .pdf")

    # 4. drift
    p_drift = subparsers.add_parser("drift", help="Verificar barreira anti-drift em subagentes/branches")
    p_drift.add_argument("--repo", default=".", help="Caminho do repositório")
    p_drift.add_argument("--staged", action="store_true", help="Inspecionar apenas arquivos staged")

    # review / consensus
    p_review = subparsers.add_parser("review", aliases=["consensus"], help="Revisão adversarial multi-modelo (Octopus / Karpathy / Superpowers)")
    p_review.add_argument("--repo", default=".", help="Caminho do repositório")
    p_review.add_argument("--staged", action="store_true", help="Inspecionar apenas arquivos staged")
    p_review.add_argument("--target", help="Arquivo específico para revisão")
    p_review.add_argument("--with-context", action="store_true", help="Incluir contexto completo dos arquivos modificados")
    p_review.add_argument("--goldfish", action="store_true", help="Modo Goldfish: revisão Red Team sem memória ou contexto extra")
    p_review.add_argument("--goal", default="", help="Objetivo declarado para validar aderência no modo Goldfish")
    p_review.add_argument("--model", default="smart", help="Modelo router FreeLLMAPI (fast/smart)")

    # 5. commit
    subparsers.add_parser("commit", help="Gerar Conventional Commit com IA cota zero")

    # 6. sync
    p_sync = subparsers.add_parser("sync", help="Sincronizar bank-memory com o GitHub")
    p_sync.add_argument("--pull-only", action="store_true", help="Apenas puxar atualizações")

    # 7. stats
    p_stats = subparsers.add_parser("stats", help="Exibir estatísticas de uso/timing ou cache sccache")
    p_stats.add_argument("--tokens", "--usage", dest="tokens", action="store_true", help="Mostrar telemetria unificada (tokens.db + freeapi.db + transcripts)")
    p_stats.add_argument("--days", type=int, default=7, help="Período em dias para estatísticas de uso")

    # 8. server
    p_server = subparsers.add_parser("server", help="Gerenciar status do servidor local FreeLLMAPI")
    p_server.add_argument("action", choices=["status", "start", "stop"], default="status", nargs="?")

    # 9. setup
    subparsers.add_parser("setup", help="Inicializar junções de skills e GEMINI.md no ambiente local")

    # 10. agent (Google Antigravity SDK + FreeLLMAPI)
    subparsers.add_parser("agent", help="Executar agente autônomo Antigravity SDK via FreeLLMAPI")

    # 11. index-memory (L0/L1/L2 progressive bank-memory index)
    subparsers.add_parser("index-memory", help="Gerar/consultar índices L0/L1/L2 do bank-memory")

    # 12. recall (BM25 + recency + semantic vector recall)
    p_recall = subparsers.add_parser("recall", help="Buscar memórias com ranking BM25 ou vetorial (--semantic)")
    p_recall.add_argument("query", nargs="?", default="", help="Termo ou pergunta de busca")
    p_recall.add_argument("--semantic", action="store_true", help="Usar índice vetorial local (bank-memory + DDC)")

    # 13. ratchet (non-regression quality baseline)
    subparsers.add_parser("ratchet", help="Executar catraca de qualidade (.quality-baseline.json)")

    # 15. docs (Context7 CLI-First)
    subparsers.add_parser("docs", add_help=False, help="Consultar documentação versionada de bibliotecas via Context7 CLI")

    # 16. scholar (Scientific Literature CLI-First)
    subparsers.add_parser("scholar", add_help=False, help="Pesquisar literatura científica e verificar citações (OpenAlex, arXiv, Crossref)")

    # 17. council (Multi-lens deliberation)
    subparsers.add_parser("council", add_help=False, help="Deliberação estruturada multi-lente via FreeLLMAPI")

    # 18. evals (Declarative skill evals)
    subparsers.add_parser("evals", add_help=False, help="Validar ou executar evals declarativos das skills")

    # 19. team (Time IA multi-modelo custo zero)
    subparsers.add_parser("team", add_help=False, help="Orquestrador Time IA (FreeLLMAPI, Ollama, Antigravity)")

    # 20. doctor (Live runtime health check)
    p_doctor = subparsers.add_parser("doctor", help="Verificar saúde do runtime vivo (portas, SQLite, hooks, Age/SOPS)")
    p_doctor.add_argument("--json", action="store_true", help="Saída em formato JSON")

    # 21. graph-obsidian (Grafo de skills e plugins no Obsidian)
    subparsers.add_parser("graph-obsidian", help="Gerar grafo [[wikilinks]] de skills e plugins em bank-memory/ecosystem-graph")

    # 22. maintain (Rotina completa de manutenção semanal do ecossistema)
    p_maint = subparsers.add_parser("maintain", help="Executar manutenção do ecossistema (audit, index-memory, graph-obsidian, semantic rebuild e curadoria opcional)")
    p_maint.add_argument("--curate", action="store_true", help="Rodar curadoria de trajetórias (custo zero via FreeLLMAPI) gerando propostas no inbox/")

    # 23. cockpit (Painel HTML autocontido somente-leitura)
    p_cockpit = subparsers.add_parser("cockpit", help="Gerar cockpit HTML autocontido em C:\\Agentes\\monitoring\\cockpit.html")
    p_cockpit.add_argument("--open", action="store_true", help="Abrir o cockpit no navegador após gerar")

    # 24. impact (Blast radius do git diff via codebase-memory-mcp CLI)
    p_impact = subparsers.add_parser("impact", help="Mapear blast radius de mudanças git via codebase-memory-mcp CLI")
    p_impact.add_argument("--repo", default=".", help="Caminho do repositório")
    p_impact.add_argument("--scope", choices=["files", "impact", "tests"], default="impact", help="Escopo da análise")
    p_impact.add_argument("--base-branch", default=None, help="Branch base para comparação")
    p_impact.add_argument("--reindex", action="store_true", help="Reindexar repositório antes da análise")
    p_impact.add_argument("--json", action="store_true", help="Saída em formato JSON")

    # 25. trace (Rastreamento de chamadas/fluxo/infra via codebase-memory-mcp CLI)
    p_trace = subparsers.add_parser("trace", help="Rastrear caminhos de chamada, dados ou infra via codebase-memory-mcp CLI")
    p_trace.add_argument("symbol", help="Nome da função ou símbolo alvo")
    p_trace.add_argument("--repo", default=".", help="Caminho do repositório")
    p_trace.add_argument("--direction", choices=["inbound", "outbound", "both"], default="both")
    p_trace.add_argument("--mode", choices=["calls", "data_flow", "cross_service", "topology", "deploy", "run"], default="calls")
    p_trace.add_argument("--depth", type=int, default=3)
    p_trace.add_argument("--reindex", action="store_true", help="Reindexar repositório antes de rastrear")
    p_trace.add_argument("--json", action="store_true", help="Saída em formato JSON")

    # 26. census (Censo pré-indexação de código/fixtures/generated e .graphifyignore)
    p_census = subparsers.add_parser("census", help="Classificar arquivos (código/fixtures/generated) e sugerir exclusões em .graphifyignore")
    p_census.add_argument("--repo", default=".", help="Caminho do repositório")
    p_census.add_argument("--write", action="store_true", help="Gravar exclusões recomendadas em .graphifyignore")
    p_census.add_argument("--json", action="store_true", help="Saída em formato JSON")

    args, remaining = parser.parse_known_args()

    if not args.subcommand:
        parser.print_help()
        return 0

    if args.subcommand == "audit":
        audit_args = ["--auto-start"]
        if args.verbose:
            audit_args.append("--verbose")
        if args.json:
            audit_args.append("--json")
        return run_py(SCRIPT_AUDIT, audit_args)

    elif args.subcommand == "distill":
        distill_args = ["--title", args.title, "--model", args.model]
        if args.task:
            distill_args.extend(["--task", args.task])
        if args.solution:
            distill_args.extend(["--solution", args.solution])
        if args.correction:
            distill_args.extend(["--correction", args.correction])
        if args.mem_type:
            distill_args.extend(["--type", args.mem_type])
        if args.tags:
            distill_args.extend(["--tags", args.tags])
        for c in args.causes:
            distill_args.extend(["--causes", c])
        for r in args.related:
            distill_args.extend(["--related", r])
        if args.no_llm:
            distill_args.append("--no-llm")
        if args.force:
            distill_args.append("--force")
        return run_py(SCRIPT_DISTILL, distill_args + remaining)

    elif args.subcommand == "lint":
        return run_py(SCRIPT_LINT, [args.target, *remaining])

    elif args.subcommand == "drift":
        drift_args = ["--repo", args.repo]
        if args.staged:
            drift_args.append("--staged")
        return run_py(SCRIPT_DRIFT, drift_args)

    elif args.subcommand in ("review", "consensus"):
        rev_args = ["--repo", args.repo, "--model", args.model]
        if args.staged:
            rev_args.append("--staged")
        if args.target:
            rev_args.extend(["--target", args.target])
        if args.with_context:
            rev_args.append("--with-context")
        if args.goldfish:
            rev_args.append("--goldfish")
        if args.goal:
            rev_args.extend(["--goal", args.goal])
        return run_py(SCRIPT_REVIEW, rev_args)

    elif args.subcommand == "commit":
        return run_py(SCRIPT_COMMIT, remaining)

    elif args.subcommand == "sync":
        sync_args = []
        if args.pull_only:
            sync_args.append("--pull-only")
        return run_py(SCRIPT_SYNC, sync_args)

    elif args.subcommand == "stats":
        TOKEN_LOGGER = Path(r"C:\Agentes\agent-toolkit\scripts\token_logger.py")
        if getattr(args, "tokens", False):
            return run_py(TOKEN_LOGGER, ["--stats", str(getattr(args, "days", 7))])
        return subprocess.run(["sccache", "--show-stats"], check=False).returncode

    elif args.subcommand == "server":
        if args.action == "status":
            return run_py(SCRIPT_SERVER, ["--status"])
        elif args.action == "stop":
            return run_py(SCRIPT_SERVER, ["--stop"])
        else:
            return run_py(SCRIPT_SERVER, ["--start"])

    elif args.subcommand == "setup":
        ps1_script = SKILLS_DIR / "setup.ps1"
        if ps1_script.exists():
            return subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(ps1_script)], check=False).returncode
        print("Erro: setup.ps1 não encontrado", file=sys.stderr)
        return 1

    elif args.subcommand == "agent":
        return run_py(SCRIPT_AGENT, remaining)

    elif args.subcommand == "index-memory":
        return run_py(SCRIPT_INDEX_MEM, remaining)

    elif args.subcommand == "recall":
        if getattr(args, "semantic", False):
            return run_py(SCRIPT_SEMANTIC_MEM, [args.query, *remaining])
        return run_py(SCRIPT_INDEX_MEM, ["--recall", args.query, *remaining])

    elif args.subcommand == "ratchet":
        return run_py(SCRIPT_RATCHET, remaining)

    elif args.subcommand == "docs":
        return run_py(SCRIPT_DOCS, remaining)

    elif args.subcommand == "scholar":
        return run_py(SCRIPT_SCHOLAR, remaining)

    elif args.subcommand == "council":
        return run_py(SCRIPT_COUNCIL, remaining)

    elif args.subcommand == "evals":
        return run_py(SCRIPT_EVALS, remaining)

    elif args.subcommand == "team":
        return run_py(SCRIPT_TEAM, remaining)

    elif args.subcommand == "doctor":
        return run_doctor(as_json=args.json)

    elif args.subcommand == "graph-obsidian":
        return run_py(SCRIPT_OBSIDIAN_GRAPH, [])

    elif args.subcommand == "maintain":
        steps = [
            ("Auditoria rápida", SCRIPT_QUICK_AUDIT, ["--quick"]),
            ("Índices L0/L1 (bank-memory)", SCRIPT_INDEX_MEM, []),
            ("Grafo Obsidian (3 anéis)", SCRIPT_OBSIDIAN_GRAPH, []),
            ("Validação de wikilinks", SCRIPT_INDEX_MEM, ["--check-links"]),
            ("Reconstrução semantic.db", SCRIPT_SEMANTIC_MEM, ["--rebuild"]),
        ]
        if getattr(args, "curate", False):
            steps.append(("Curadoria de skills (inbox/)", SCRIPT_CURATE, []))
        overall = 0
        for label, script, sargs in steps:
            print(f"\n=== [maintain] {label} ===")
            rc = run_py(script, sargs)
            if rc != 0:
                print(f"[WARN] Etapa '{label}' retornou código {rc}", file=sys.stderr)
                overall = rc
        print("\n=== [maintain] Reindexação code-graph (moderate) ===")
        rc_cbm = _reindex_cbm_projects()
        if rc_cbm != 0:
            print(f"[WARN] Etapa 'code-graph' retornou código {rc_cbm}", file=sys.stderr)
            overall = rc_cbm
        return overall

    elif args.subcommand == "cockpit":
        cockpit_args = ["--open"] if args.open else []
        return run_py(SCRIPT_COCKPIT, cockpit_args + remaining)

    elif args.subcommand == "impact":
        proj, rc = _resolve_cbm_project(Path(args.repo), reindex=args.reindex)
        if rc != 0 or not proj:
            return rc or 1
        cmd = [str(BIN_CBM), "cli", "--quiet", "detect_changes", "--project", proj, "--scope", args.scope]
        if args.base_branch:
            cmd.extend(["--base-branch", args.base_branch])
        if args.json:
            cmd.extend(["--format", "json"])
        return subprocess.run(cmd + remaining, check=False).returncode

    elif args.subcommand == "trace":
        proj, rc = _resolve_cbm_project(Path(args.repo), reindex=args.reindex)
        if rc != 0 or not proj:
            return rc or 1
        cmd = [
            str(BIN_CBM), "cli", "--quiet", "trace_path",
            "--project", proj, "--function-name", args.symbol,
            "--direction", args.direction, "--mode", args.mode, "--depth", str(args.depth),
        ]
        if args.json:
            cmd.extend(["--format", "json"])
        return subprocess.run(cmd + remaining, check=False).returncode

    elif args.subcommand == "census":
        c_args = ["census", args.repo]
        if args.write:
            c_args.append("--write")
        if args.json:
            c_args.append("--json")
        return run_py(SCRIPT_GRAPHIFY_RUNNER, c_args + remaining)

    return 0

if __name__ == "__main__":
    sys.exit(main())
