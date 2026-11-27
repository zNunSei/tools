# Projetos Tools (`C:\Projetos\tools`)

Repositório privado com os runtimes e binários locais do ecossistema:

- `freellmapi/`: roteador local OpenAI-compatible na porta `3001` (preserva cota nativa do Antigravity).
- `omnibridge-mcp/`: servidor MCP para controle ao vivo de AutoCAD, Civil 3D, Revit e QGIS.
- `bin/`: binários portáteis ArtCraft (`cadcraft`, `wordcraft`, `gridcraft`, `deckcraft`, `pdfcraft`, `photocraft`), distribuídos via GitHub Release `v1.0.0` por excederem 100 MB.

## Instalação em um novo computador

```powershell
git clone https://github.com/zNunSei/projetos-tools.git C:\Projetos\tools
cd C:\Projetos\tools
.\setup-tools.ps1
```

Depois, copie ou crie `C:\Projetos\tools\freellmapi\.env` com sua `FREELLMAPI_API_KEY`.
