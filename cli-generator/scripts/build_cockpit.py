#!/usr/bin/env python3
"""Generate a self-contained, read-only ecosystem status cockpit HTML."""

from __future__ import annotations
import argparse, html, json, shutil, sqlite3, subprocess, sys, webbrowser
from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any

FREEAPI_DB = Path(r"C:\Agentes\tools\freellmapi\server\data\freeapi.db")
TOKENS_DB = Path(r"C:\Agentes\monitoring\token-tracker\tokens.db")
TEAM_DB = Path(r"C:\Agentes\monitoring\orchestrator\team_state.db")
SEMANTIC_DB = Path(r"C:\Agentes\monitoring\memory-index\semantic.db")
SKILL_INDEX_JSON = Path(r"C:\Agentes\agent-toolkit\skill-index.json")
SKILL_TRIGGERS_JSON = Path(r"C:\Agentes\agent-toolkit\skill-triggers.json")
DEFAULT_OUTPUT = Path(r"C:\Agentes\monitoring\cockpit.html")
TEAM_TABLES = ("tasks", "steps", "messages", "notifications", "events", "agent_contexts", "diff_cache")
REPOS = (
    ("agent-toolkit", Path(r"C:\Agentes\agent-toolkit")),
    ("tools", Path(r"C:\Agentes\tools")),
    ("bank-memory", Path(r"C:\Agentes\bank-memory")),
    ("civil-core", Path(r"C:\Projetos\civil-core")),
    ("pato-software", Path(r"C:\Projetos\pato-software")),
)


def _ro_connect(db_path: Path) -> sqlite3.Connection:
    if not db_path.is_file():
        raise FileNotFoundError(f"ausente: {db_path}")
    return sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True, timeout=2.0)


def _num(val: int | float | None) -> str:
    return f"{int(val or 0):,}".replace(",", ".")


def _tok(val: int | float | None) -> str:
    n = float(val or 0)
    return f"{n / 1e6:.2f}M" if n >= 1e6 else (f"{n / 1e3:.1f}K" if n >= 1e3 else str(int(n)))


def _esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def collect_freeapi(errors: list[str]) -> dict[str, Any]:
    data: dict[str, Any] = {"platforms": [], "hourly": [], "keys": {}, "models": (0, 0), "cooldowns": 0}
    try:
        with closing(_ro_connect(FREEAPI_DB)) as con:
            total, ok, err, canc, tin, tout, lat = con.execute(
                "SELECT COUNT(*), SUM(status='success'), SUM(status='error'), SUM(status='canceled'), "
                "COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0), COALESCE(AVG(latency_ms),0) FROM requests"
            ).fetchone()
            data.update(total=total or 0, success=ok or 0, error=err or 0, canceled=canc or 0,
                        in_tokens=tin or 0, out_tokens=tout or 0, avg_latency_ms=round(lat or 0))
            data["platforms"] = con.execute(
                "SELECT platform, COUNT(*), SUM(status='success'), COALESCE(SUM(input_tokens+output_tokens),0) "
                "FROM requests GROUP BY platform ORDER BY 2 DESC LIMIT 8"
            ).fetchall()
            data["hourly"] = con.execute(
                "SELECT hour, total_requests, success_count, error_count, input_tokens+output_tokens "
                "FROM request_hourly ORDER BY hour DESC LIMIT 8"
            ).fetchall()
            data["keys"] = dict(con.execute("SELECT status, COUNT(*) FROM api_keys WHERE enabled=1 GROUP BY status").fetchall())
            m = con.execute("SELECT COUNT(*), COALESCE(SUM(enabled),0) FROM models").fetchone()
            data["models"], data["cooldowns"] = (m[0] or 0, m[1] or 0), con.execute("SELECT COUNT(*) FROM rate_limit_cooldowns").fetchone()[0] or 0
    except (OSError, sqlite3.Error) as exc:
        errors.append(f"freeapi.db: {exc}")
    return data


def collect_tokens(errors: list[str]) -> dict[str, Any]:
    data: dict[str, Any] = {"rows": 0, "in_tokens": 0, "out_tokens": 0, "cost": 0.0, "skills": []}
    try:
        with closing(_ro_connect(TOKENS_DB)) as con:
            row = con.execute(
                "SELECT COUNT(*), COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0), "
                "COALESCE(SUM(estimated_cost_usd),0) FROM usage"
            ).fetchone()
            data.update(rows=row[0], in_tokens=row[1], out_tokens=row[2], cost=float(row[3]))
            data["skills"] = con.execute(
                "SELECT COALESCE(skill,'?'), COUNT(*), COALESCE(SUM(input_tokens+output_tokens),0), "
                "MAX(timestamp) FROM usage GROUP BY skill ORDER BY 3 DESC LIMIT 6"
            ).fetchall()
    except (OSError, sqlite3.Error) as exc:
        errors.append(f"tokens.db: {exc}")
    return data


def collect_team(errors: list[str]) -> dict[str, Any]:
    data: dict[str, Any] = {"counts": {}, "task_status": []}
    try:
        with closing(_ro_connect(TEAM_DB)) as con:
            for tbl in TEAM_TABLES:
                data["counts"][tbl] = con.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
            data["task_status"] = con.execute("SELECT status, COUNT(*) FROM tasks GROUP BY status ORDER BY 2 DESC").fetchall()
    except (OSError, sqlite3.Error) as exc:
        errors.append(f"team_state.db: {exc}")
    return data


def collect_semantic(errors: list[str]) -> dict[str, Any]:
    data: dict[str, Any] = {"chunks": 0, "sources": 0, "contexts": []}
    try:
        with closing(_ro_connect(SEMANTIC_DB)) as con:
            data["chunks"] = con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            data["sources"] = con.execute("SELECT COUNT(DISTINCT source_path) FROM chunks").fetchone()[0]
            data["contexts"] = con.execute(
                "SELECT CASE WHEN dir_context='' THEN '(sem contexto)' ELSE dir_context END, COUNT(*) "
                "FROM chunks GROUP BY 1 ORDER BY 2 DESC LIMIT 8"
            ).fetchall()
    except (OSError, sqlite3.Error) as exc:
        errors.append(f"semantic.db: {exc}")
    return data


def collect_skills(errors: list[str]) -> dict[str, Any]:
    data: dict[str, Any] = {"core": 0, "plugins": 0, "plugin_skills": 0, "tools": 0, "triggers": 0, "top": []}
    try:
        idx = json.loads(SKILL_INDEX_JSON.read_text(encoding="utf-8"))
        trg = json.loads(SKILL_TRIGGERS_JSON.read_text(encoding="utf-8"))
        plugins = idx.get("plugins", {})
        counts = Counter(name for targets in trg.values() for name in targets)
        data.update(core=len(idx.get("core", [])), plugins=len(plugins),
                    plugin_skills=sum(len(v) for v in plugins.values()),
                    tools=len(idx.get("tools", {})), triggers=len(trg), top=counts.most_common(8))
    except (OSError, json.JSONDecodeError, TypeError) as exc:
        errors.append(f"skills JSON: {exc}")
    return data


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "--no-optional-locks", "-C", str(repo), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5, check=False,
    )


def collect_repos(errors: list[str]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for name, path in REPOS:
        if not (path / ".git").exists():
            results.append({"name": name, "path": str(path), "branch": "-", "dirty": -1, "head": "ausente"})
            errors.append(f"git {name}: repositório ausente em {path}")
            continue
        try:
            st = _git(path, "status", "--porcelain")
            br = _git(path, "branch", "--show-current")
            lg = _git(path, "log", "-1", "--format=%h | %cs | %s")
            if st.returncode != 0:
                raise RuntimeError(st.stderr.strip() or f"exit {st.returncode}")
            dirty = sum(1 for ln in st.stdout.splitlines() if ln.strip())
            results.append({"name": name, "path": str(path), "branch": br.stdout.strip() or "HEAD",
                            "dirty": dirty, "head": lg.stdout.strip()[:90] if lg.returncode == 0 else "-"})
        except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
            results.append({"name": name, "path": str(path), "branch": "erro", "dirty": -1, "head": str(exc)[:60]})
            errors.append(f"git {name}: {exc}")
    return results


def collect_disk(errors: list[str]) -> dict[str, Any]:
    try:
        total, used, free = shutil.disk_usage("C:\\")
        gb = 1024 ** 3
        return {"total_gb": total / gb, "used_gb": used / gb, "free_gb": free / gb, "pct": (used / total * 100.0) if total else 0.0}
    except OSError as exc:
        errors.append(f"disco C:: {exc}")
        return {"total_gb": 0.0, "used_gb": 0.0, "free_gb": 0.0, "pct": 0.0}


def _bar_rows(items: list[tuple[str, int, str]]) -> str:
    if not items:
        return '<p class="muted">Sem registros.</p>'
    peak = max(v for _, v, _ in items) or 1
    return "".join(
        f'<div class="bar-row"><div class="bar-head"><span>{_esc(lbl)}</span>'
        f'<span class="muted">{_esc(meta)}</span></div>'
        f'<div class="track"><div class="fill" style="width:{max(2, round(val / peak * 100)) if val > 0 else 0}%"></div></div></div>'
        for lbl, val, meta in items
    )


def render_html(s: dict[str, Any]) -> str:
    fa, tk, tm, sem, sk, disk, errs = s["freeapi"], s["tokens"], s["team"], s["semantic"], s["skills"], s["disk"], s["errors"]
    ok_rate = f"{fa['success'] / fa['total'] * 100:.1f}%" if fa.get("total") else "-"
    keys_ok, keys_tot = fa["keys"].get("healthy", 0), sum(fa["keys"].values())
    banner = ('<div class="alert">' + "".join(f"<div>{_esc(e)}</div>" for e in errs) + "</div>") if errs else ""
    plat_bars = _bar_rows([(p, n, f"{ok or 0}/{n} ok · {_tok(tok)}") for p, n, ok, tok in fa["platforms"]])
    hourly_rows = "".join(
        f"<tr><td>{_esc(h)}</td><td>{_num(t)}</td><td>{_num(ok)}</td><td>{_num(er)}</td><td>{_tok(tok)}</td></tr>"
        for h, t, ok, er, tok in fa["hourly"]
    ) or '<tr><td colspan="5" class="muted">Sem histórico horário.</td></tr>'
    tok_rows = "".join(
        f"<tr><td>{_esc(n)}</td><td>{_num(c)}</td><td>{_tok(tok)}</td><td>{_esc((ts or '-')[:16])}</td></tr>"
        for n, c, tok, ts in tk["skills"]
    ) or '<tr><td colspan="4" class="muted">Sem registros.</td></tr>'
    team_rows = "".join(f"<tr><td>{_esc(k)}</td><td>{_num(v)}</td></tr>" for k, v in tm["counts"].items())
    sem_bars = _bar_rows([(ctx.replace(" L0 Abstract — ", " "), n, _num(n)) for ctx, n in sem["contexts"]])
    trg_bars = _bar_rows([(name, n, f"{n} gatilhos") for name, n in sk["top"]])
    repo_rows = "".join(
        f"<tr><td><strong>{_esc(r['name'])}</strong><div class=\"sub\">{_esc(r['path'])}</div></td><td>{_esc(r['branch'])}</td>"
        f"<td><span class=\"pill {'ok' if r['dirty'] == 0 else ('bad' if r['dirty'] < 0 else 'warn')}\">"
        f"{'limpo' if r['dirty'] == 0 else ('erro' if r['dirty'] < 0 else str(r['dirty']) + ' alt.')}</span></td>"
        f"<td class=\"mono\">{_esc(r['head'])}</td></tr>" for r in s["repos"]
    )
    disk_cls = "bad" if disk["pct"] >= 90 else ("warn" if disk["pct"] >= 80 else "ok")
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Antigravity Ecosystem Cockpit</title>
<style>
:root{{--bg:#f4f6f9;--card:#fff;--fg:#111827;--muted:#64748b;--line:#e2e8f0;--acc:#2563eb;--ok:#16a34a;--warn:#d97706;--bad:#dc2626}}
@media(prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#0b1120;--card:#111827;--fg:#e5e7eb;--muted:#94a3b8;--line:#1f2937;--acc:#60a5fa}}}}
:root[data-theme="dark"]{{--bg:#0b1120;--card:#111827;--fg:#e5e7eb;--muted:#94a3b8;--line:#1f2937;--acc:#60a5fa}}
*{{box-sizing:border-box}}body{{margin:0;padding:20px;font:14px/1.45 system-ui,-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--fg)}}
.wrap{{max-width:1280px;margin:0 auto}}header{{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:16px}}
h1{{margin:0;font-size:20px}}h2{{margin:0 0 10px;font-size:15px}}.muted,.sub{{color:var(--muted);font-size:12px}}.mono{{font-family:ui-monospace,Consolas,monospace;font-size:12px}}
button{{border:1px solid var(--line);background:var(--card);color:var(--fg);padding:6px 12px;border-radius:8px;cursor:pointer}}
.alert{{border:1px solid var(--bad);background:color-mix(in srgb,var(--bad) 12%,transparent);padding:10px 12px;border-radius:8px;margin-bottom:14px;font-size:12px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:10px;margin-bottom:14px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:14px;margin-bottom:14px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;overflow-x:auto}}
.kpi-v{{font-size:22px;font-weight:700;margin:4px 0}}.track{{height:8px;background:var(--line);border-radius:99px;overflow:hidden}}
.fill{{height:100%;background:var(--acc);border-radius:99px}}.fill.ok{{background:var(--ok)}}.fill.warn{{background:var(--warn)}}.fill.bad{{background:var(--bad)}}
.bar-row{{margin-bottom:8px}}.bar-head{{display:flex;justify-content:space-between;gap:8px;font-size:12px;margin-bottom:3px}}
table{{width:100%;border-collapse:collapse;font-size:12px}}th,td{{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}}
th{{color:var(--muted);font-weight:600}}.pill{{display:inline-block;padding:2px 8px;border-radius:99px;font-size:11px;font-weight:600;border:1px solid currentColor}}
.pill.ok{{color:var(--ok)}}.pill.warn{{color:var(--warn)}}.pill.bad{{color:var(--bad)}}footer{{color:var(--muted);font-size:12px;margin-top:8px}}
</style></head><body><div class="wrap">
<header><div><h1>Antigravity Ecosystem Cockpit</h1><div class="muted">Gerado em {_esc(s['generated_at'])} · leitura direta (somente-leitura)</div></div>
<button id="themeBtn" type="button">Alternar tema</button></header>{banner}
<section class="kpis">
<div class="card"><div class="muted">FreeLLMAPI</div><div class="kpi-v">{_num(fa.get('total'))}</div><div class="muted">{ok_rate} sucesso · {fa.get('avg_latency_ms',0)} ms</div></div>
<div class="card"><div class="muted">Tokens FreeLLMAPI</div><div class="kpi-v">{_tok(fa.get('in_tokens',0)+fa.get('out_tokens',0))}</div><div class="muted">in {_tok(fa.get('in_tokens'))} · out {_tok(fa.get('out_tokens'))}</div></div>
<div class="card"><div class="muted">Chaves & Modelos</div><div class="kpi-v">{keys_ok}/{keys_tot}</div><div class="muted">{fa['models'][1]}/{fa['models'][0]} modelos · {fa['cooldowns']} cooldown</div></div>
<div class="card"><div class="muted">Tokens Locais</div><div class="kpi-v">{_tok(tk['in_tokens']+tk['out_tokens'])}</div><div class="muted">{_num(tk['rows'])} regs · US$ {tk['cost']:.4f}</div></div>
<div class="card"><div class="muted">Memória Semântica</div><div class="kpi-v">{_num(sem['chunks'])}</div><div class="muted">{_num(sem['sources'])} fontes indexadas</div></div>
<div class="card"><div class="muted">Skills & Gatilhos</div><div class="kpi-v">{sk['core']+sk['plugin_skills']}</div><div class="muted">{sk['core']} core · {sk['plugins']} plugins · {sk['triggers']} gatilhos</div></div>
<div class="card"><div class="muted">Disco C:</div><div class="kpi-v">{disk['pct']:.1f}%</div><div class="muted">{disk['free_gb']:.1f} GiB livres de {disk['total_gb']:.1f}</div></div>
</section>
<section class="grid"><div class="card"><h2>FreeLLMAPI — Plataformas</h2>{plat_bars}</div>
<div class="card"><h2>FreeLLMAPI — Histórico horário</h2><table><thead><tr><th>Hora</th><th>Total</th><th>OK</th><th>Erro</th><th>Tokens</th></tr></thead><tbody>{hourly_rows}</tbody></table></div></section>
<section class="grid"><div class="card"><h2>tokens.db — Uso por skill</h2><table><thead><tr><th>Skill</th><th>Regs</th><th>Tokens</th><th>Último</th></tr></thead><tbody>{tok_rows}</tbody></table></div>
<div class="card"><h2>team_state.db — Tabelas</h2><table><thead><tr><th>Tabela</th><th>Registros</th></tr></thead><tbody>{team_rows}</tbody></table></div></section>
<section class="grid"><div class="card"><h2>semantic.db — Contextos</h2>{sem_bars}</div>
<div class="card"><h2>skill-triggers.json — Top destinos</h2>{trg_bars}<div class="muted">Tools em skill-index.json: {sk['tools']}</div></div></section>
<section class="card" style="margin-bottom:14px"><h2>Repositórios Git</h2><table><thead><tr><th>Repo</th><th>Branch</th><th>Estado</th><th>HEAD</th></tr></thead><tbody>{repo_rows}</tbody></table></section>
<section class="card"><h2>Armazenamento C:</h2><div class="bar-head"><span>{disk['used_gb']:.1f} GiB usados</span><span>{disk['free_gb']:.1f} GiB livres / {disk['total_gb']:.1f} GiB</span></div><div class="track"><div class="fill {disk_cls}" style="width:{min(100,round(disk['pct']))}%"></div></div></section>
<footer>Fontes: freeapi.db, tokens.db, team_state.db, semantic.db, skill-index.json, skill-triggers.json, git (5 repos) e C:.</footer>
</div><script>
const root=document.documentElement,k='cockpit-theme';
try{{const v=localStorage.getItem(k);if(v)root.dataset.theme=v}}catch(e){{console.warn('localStorage:',e)}}
document.getElementById('themeBtn').onclick=()=>{{const c=root.dataset.theme||(matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light');const n=c==='dark'?'light':'dark';root.dataset.theme=n;try{{localStorage.setItem(k,n)}}catch(e){{console.warn('localStorage:',e)}}}};
</script></body></html>"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Build self-contained ecosystem cockpit HTML.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Caminho do HTML de saída")
    parser.add_argument("--open", action="store_true", help="Abrir no navegador padrão após gerar")
    args = parser.parse_args()
    errors: list[str] = []
    snapshot = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "freeapi": collect_freeapi(errors), "tokens": collect_tokens(errors),
        "team": collect_team(errors), "semantic": collect_semantic(errors),
        "skills": collect_skills(errors), "repos": collect_repos(errors),
        "disk": collect_disk(errors), "errors": errors,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.output.with_suffix(args.output.suffix + ".tmp")
    tmp.write_text(render_html(snapshot), encoding="utf-8")
    tmp.replace(args.output)
    print(f"[OK] Cockpit gerado em {args.output} ({args.output.stat().st_size} bytes)")
    for err in errors:
        print(f"[WARN] {err}", file=sys.stderr)
    if args.open:
        webbrowser.open(args.output.resolve().as_uri())
    return 0


if __name__ == "__main__":
    sys.exit(main())
