# FreeLLMAPI Model Routing & Compression Stack

Architecture and model taxonomy of the local FreeLLMAPI router (`http://localhost:3001/v1`).

## 1. Model Taxonomy & Aliases

| Alias | Target Tier | Best For |
| :--- | :--- | :--- |
| `auto:fast` (`fast`) | Ultra-low latency free tier | Quick classification, spell checking, boilerplate filtering |
| `auto:smart` (`smart`, `coding`) | High reasoning capability | Code generation, complex refactoring, mathematical analysis |
| `auto` (`balanced`) | Balanced throughput/quality | General summarization, documentation drafting |
| `fusion` | Multi-provider consensus | Complex architectural decisions, multi-model cross-checking |

## 2. Stacked Compression Architecture

When querying via `call_freellmapi.py --compress stacked`:
1. **Headroom SmartCrusher**: Compresses JSON payloads and tabular data.
2. **RTK Line Trimmer**: Strips ANSI escape codes, terminal noise, and blank padding.
3. **Caveman Filler Removal**: Strips conversational filler and boilerplate.
4. **Result**: 20% to 95% input token reduction before the payload reaches external providers.
