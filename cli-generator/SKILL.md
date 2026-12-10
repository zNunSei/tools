---
name: cli-generator
description: Convert any desktop software, GUI application, or codebase into an agent-native CLI with stateful REPL, structured JSON output, undo/redo, and automated SKILL.md generation via the HKUDS CLI-Anything framework.
---

# CLI Generator

Transforms traditional GUI and desktop applications into structured, scriptable CLIs with JSON output for AI coding agents.

## Core Capabilities

- **Automated CLI Generation**: Reverse-engineers software interfaces into Typer/Click CLIs with `--json` and REPL.
- **Auto Manifest**: Generates standard `SKILL.md` following the Hub & Modular References standard.
- **Desktop Bridge**: Deep linking into editors (Sublime Text) and browsers (Zen Browser).

## Modular References

- **5-phase generation harness**: [generator-pipeline.md](references/generator-pipeline.md)
- **Pre-packaged wrappers catalog**: [wrappers-catalog.md](references/wrappers-catalog.md)

## Fast-Path CLI Tools

```bash
# Wrap a new desktop program
python C:\Agentes\agent-toolkit\cli-generator\cli-anything-plugin\repl_skin.py --target "<programa>"

# Open file in Sublime Text at exact line/col
python C:\Agentes\agent-toolkit\cli-generator\scripts\desktop_bridge.py subl <arquivo> -l <linha> -c <coluna>

# Open preview in Zen Browser
python C:\Agentes\agent-toolkit\cli-generator\scripts\desktop_bridge.py zen <url_ou_html>
```

## Integração automática (Handoffs)
- **Auditoria obrigatória**: toda skill gerada por `forge_cli_skill.py` deve ser auditada por `skill-governor` (`audit_with_freellmapi.py`) antes de entrar em uso.
- **Eficiência e código**: aplicar `rtk` nos comandos gerados, manter wrappers enxutos com `code-minimalist` e redigir docs via `human-writer`.
- **Registro e sincronização**: rodar `setup.ps1` e versionar via `git-hygiene`.
