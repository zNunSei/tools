# FreeLLMAPI Server Lifecycle & Multi-Chat Safety

Operating rules for the shared FreeLLMAPI background server process.

## 1. Multi-Chat Safety

- The local FreeLLMAPI router (`http://localhost:3001/v1`) serves multiple concurrent conversations and workspaces.
- **Never stop or kill the FreeLLMAPI server automatically at the end of a session.** Other chats may be querying it simultaneously.
- Only stop the server when the user explicitly requests shutdown.

## 2. Preventing "1 task remaining" Hangs

- "1 task remaining" occurs when an agent runs `run_command` with `IsDaemon: true` or exceeds `WaitMsBeforeAsync`, leaving an unmonitored task in Antigravity.
- `call_freellmapi.py` automatically spawns the server as an independent Windows detached process (`DETACHED_PROCESS`).
- It never attaches to Antigravity's task monitor and finishes well within synchronous wait limits (`WaitMsBeforeAsync: 10000`).
