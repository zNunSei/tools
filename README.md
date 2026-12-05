# Tools (`C:\Projetos\tools`)

Repositório público com os runtimes e binários locais do ecossistema Antigravity:

- `freellmapi/`: roteador local compatível com OpenAI na porta `3001` (preserva cota nativa do Antigravity).
- `omnibridge-mcp/`: servidor MCP para controle ao vivo de AutoCAD, Civil 3D, Revit e QGIS.
- `bin/`: binários portáteis ArtCraft (`cadcraft`, `wordcraft`, `gridcraft`, `deckcraft`, `pdfcraft`, `photocraft`), distribuídos via GitHub Release `v1.0.0` por excederem 100 MB, `obscura/` (`v0.2.8`, variante padrão com renderização e sem stealth, baixado da release oficial com validação SHA256) e `rust-anything/` (`v5.1.1`, modo CLI-only sem MCP, baixado da release oficial com validação SHA256).

## Instalação completa em um computador novo

Pré-requisitos no Windows: Git, GitHub CLI autenticado (`gh auth login`), Python 3.11+ e Node.js 20+.

1. **Instalar skills, submódulos e regras (`agent-toolkit`)**:
   ```powershell
   git clone --recurse-submodules https://github.com/zNunSei/agent-toolkit.git C:\Projetos\agent-toolkit
   cd C:\Projetos\agent-toolkit
   powershell -ExecutionPolicy Bypass -File .\setup.ps1
   git config core.hooksPath .githooks
   ```
2. **Instalar ferramentas e binários (`tools`)**:
   ```powershell
   git clone https://github.com/zNunSei/tools.git C:\Projetos\tools
   cd C:\Projetos\tools
   powershell -ExecutionPolicy Bypass -File .\setup-tools.ps1
   ```
   *(O `setup-tools.ps1` baixa `artcraft-bin-win-x64.zip` da Release `v1.0.0` para `bin/`, baixa e valida o Obscura `v0.2.8` em `bin/obscura/` e o Rust Anything `v5.1.1` em `bin/rust-anything/` adicionando-os ao `PATH` do usuário, instala `omnibridge-mcp` e prepara o `freellmapi`.)*
3. **Clonar a memória declarativa opcional (`bank-memory`, privado)**:
   ```powershell
   git clone https://github.com/zNunSei/bank-memory.git C:\Projetos\bank-memory
   ```
4. **Configurar segredos e Google Drive**:
   - Se `C:\Projetos\tools\freellmapi\.env` não existir, crie-o com `FREELLMAPI_API_KEY=...` antes de iniciar o `FreeLLMAPI` (esse arquivo nunca é salvo no Git).
   - Autentique os plugins `gdrive`, `gdocs` e `gsheets` no Antigravity se usar pastas pessoais (IDs privados ficam em `bank-memory`).
5. **Iniciar e validar**:
   ```powershell
   python C:\Projetos\agent-toolkit\cli-generator\scripts\ecosystem.py server start
   python C:\Projetos\agent-toolkit\cli-generator\scripts\ecosystem.py audit
   ```

## Licenças de terceiros

Os componentes integrados mantêm suas licenças originais: `freellmapi` (MIT), `omnibridge-mcp` (MIT), `ArtCraft` (MIT / Apache-2.0), `obscura` e `rust-anything` (conforme releases oficiais).
