---
name: llm-router
description: Delegate heavy LLM reasoning, code generation, summarization, translation, or batch analysis to the local FreeLLMAPI router (http://localhost:3001/v1) enhanced with Headroom + RTK + Caveman stacked compression to save Gemini Pro quota.
---

# LLM Router (FreeLLMAPI)

Delegates heavy reasoning, code generation, and analysis to the local FreeLLMAPI router (`http://localhost:3001/v1`) with stacked token compression to save Gemini Pro quota.

## Quota-Saving Rules

- **Default Delegation**: Delegate heavy reasoning, drafting, code generation, and long file analysis to FreeLLMAPI.
- **Model Reporting**: Always report which model/provider executed the task via `routed_via`.
- **Multi-Chat Safety**: Never kill or stop the shared server process automatically.

## Modular References

- **Model taxonomy and stacked compression**: [models-and-routing.md](references/models-and-routing.md)
- **Server lifecycle and multi-chat safety**: [server-lifecycle.md](references/server-lifecycle.md)

## Fast-Path CLI Tools

```bash
# Query FreeLLMAPI with smart model and stacked compression
python C:\Projetos\agent-toolkit\llm-router\scripts\call_freellmapi.py --model smart --compress stacked --prompt "<prompt>"

# Check server status and healthy providers
python C:\Projetos\agent-toolkit\llm-router\scripts\call_freellmapi.py --status

# Explicit server stop (only when user asks)
python C:\Projetos\agent-toolkit\llm-router\scripts\call_freellmapi.py --stop
```
