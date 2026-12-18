# Tools (`C:\Agentes\tools`)

Repositório público com os runtimes e a CLI unificada do ecossistema Antigravity:

- `cli-generator/`: CLI unificada `ecosystem.py` (`audit`, `doctor`, `maintain`, `graph-obsidian`, `stats --usage`, `team`, `recall`, `review`, `ratchet`, `net`, `docs`, `scholar`) e `tailscale_mesh.py`.
- `freellmapi/`: roteador local compatível com OpenAI na porta `3001`.
- `agx/`: ponte opcional do Gemini Web (`xsser/agx`, ignorada no Git) expondo gateway OpenAI na porta `18080` para uso prioritário no `FreeLLMAPI`.
- `gemini-app2api/`: gateway OAuth HTTP/2, CLI (`gemini-app`, `gemini-gateway`) e base do plugin `agy-gemini-app` (`agy-gemini-app_mcp`, instalado em `~/.gemini/config/plugins/agy-gemini-app`), ignorado no Git.
- `omnibridge-mcp/`: servidor MCP para controle ao vivo de AutoCAD, Civil 3D, Revit e QGIS.
- `bin/`: pasta local para binários portáteis externos (ArtCraft via Release `v1.0.0`, Obscura, Rust Anything, `fastsh`, conversores DDC — ignorados no Git).

## Instalação em um computador novo

Pré-requisitos no Windows: Git, GitHub CLI (`gh auth login`), Python 3.12+ e Node.js 22+.

1. **Instalar skills, submódulos e regras (`agent-toolkit`)**:
   ```powershell
   git clone --recurse-submodules https://github.com/zNunSei/agent-toolkit.git C:\Agentes\agent-toolkit
   cd C:\Agentes\agent-toolkit
   powershell -ExecutionPolicy Bypass -File .\setup.ps1
   ```
2. **Instalar ferramentas e binários (`tools`)**:
   ```powershell
   git clone https://github.com/zNunSei/tools.git C:\Agentes\tools
   cd C:\Agentes\tools
   powershell -ExecutionPolicy Bypass -File .\setup-tools.ps1
   ```
3. **Configurar segredos locais do FreeLLMAPI**:
   - Crie `C:\Agentes\tools\freellmapi\.env` com `FREELLMAPI_API_KEY=...` (nunca versionado no Git).
4. **Iniciar e validar**:
   ```powershell
   python C:\Agentes\tools\cli-generator\scripts\ecosystem.py server start
   python C:\Agentes\tools\cli-generator\scripts\ecosystem.py audit
   ```

## Licenças

`freellmapi` (MIT), `omnibridge-mcp` (MIT) e binários externos em `bin/` mantêm suas respectivas licenças originais.
