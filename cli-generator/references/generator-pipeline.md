# CLI Generator Architecture & Harness

Converts GUI desktop applications and native tools into agent-executable CLIs without screen coordinate hacks.

## 5-Phase Harness Workflow

1. **Phase 1: Analyze**
   - Inspect executable flags, IPC sockets, COM interfaces, or configuration files.
2. **Phase 2: Design**
   - Plan command taxonomy (`inspect`, `create`, `modify`, `export`) and state management.
3. **Phase 3: Implement**
   - Code the Click/Typer CLI with mandatory `--json` output support.
4. **Phase 4: Test**
   - Run unit and end-to-end integration tests.
5. **Phase 5: Manifest**
   - Generate a clean `SKILL.md` (<120 lines) and link it to Antigravity's skill catalog.

## REPL & State Management

- Interactive REPL mode with session state and undo/redo stacks.
- Output always structured as parseable JSON when requested with `--json`.
