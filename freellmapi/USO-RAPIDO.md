# Guia Rápido — FreeLLMAPI

O **FreeLLMAPI** está instalado e compilado nesta pasta (`C:\Projetos\agent-toolkit\FreeLLMAPI`), incluindo uma versão portátil do Node.js v22 em `.tools\node`.

## 1. Como iniciar

- **Clique duplo** em `start-freellmapi.bat`, **ou**
- Pelo terminal (PowerShell):
  ```powershell
  cd C:\Projetos\agent-toolkit\FreeLLMAPI
  .\start-freellmapi.ps1
  ```
- Para rodar em modo desenvolvimento (com hot-reload do Vite na porta `5173`):
  ```powershell
  .\start-freellmapi.ps1 -Dev
  ```

## 2. Primeiro acesso e configuração

1. Com o servidor rodando, abra no navegador: **http://localhost:3001**
2. Crie a conta inicial do painel (email e senha).
3. Vá na página **Keys** e adicione suas chaves gratuitas dos provedores (ex: Google Gemini, Groq, Cerebras, OpenRouter, Mistral, Cloudflare, Cohere, NVIDIA, HuggingFace, etc.).
4. Copie a sua **Unified API Key** (`freellmapi-...`) no topo da página **Keys**.
5. Ajuste a ordem de fallback ou escolha a estratégia de roteamento na página **Models**.

## 3. Como usar com clientes compatíveis com OpenAI

Use `http://localhost:3001/v1` como `base_url` e a sua **Unified API Key** como `api_key`:

### Python (`openai`)
```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:3001/v1",
    api_key="freellmapi-sua-chave-unificada",
)

response = client.chat.completions.create(
    model="auto",  # ou "auto:fast", "auto:smart", ou um id específico
    messages=[{"role": "user", "content": "Olá! Quem é você?"}],
)
print(response.choices[0].message.content)
```

### Agentes de código (Claude Code, Codex, Gemini CLI, Cursor, etc.)
Você também pode configurar agentes automaticamente usando a CLI incluída:
```powershell
$env:PATH = "C:\Projetos\agent-toolkit\FreeLLMAPI\.tools\node;$env:PATH"
node cli\dist\index.js --help
```

## 4. Arquivos importantes

- `.env` — contém `ENCRYPTION_KEY` (gerada automaticamente para criptografar suas chaves) e `PORT=3001`.
- `server/data/` — banco SQLite local onde chaves e histórico ficam salvos.
- `.tools/node/` — Node.js v22.23.5 portátil usado pelo projeto.
