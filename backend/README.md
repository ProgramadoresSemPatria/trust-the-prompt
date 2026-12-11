# Trust the Prompt — API (FastAPI)

Login, trilhas, prova, nota e certificado. O motor em `assessment/` é importado por este processo.

## Linux

Python 3.12+. Postgres 15+ é opcional (Docker em `infra/docker-compose.yml`, Neon ou Supabase). Sem Postgres, o SQLite do `.env.example` basta para desenvolver.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn src.app.main:app --reload --port 8000
```

- Swagger: `http://localhost:8000/docs`
- Health: `http://localhost:8000/health`

### Gemini API

O `.env.example` já usa Gemini pela API compatível com OpenAI. Copie-o para `.env` e preencha `LLM_API_KEY` com uma chave criada no Google AI Studio:

```bash
cp .env.example .env
# Edite LLM_API_KEY no .env; não coloque a chave no frontend nem no Git.
```

As configurações padrão são `LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai`, `LLM_MODEL=gemini-3.5-flash-lite` e o mesmo modelo para `LLM_HELPER_MODEL`. `GROK_API_KEY` continua disponível como fallback legado.

```bash
alembic upgrade head
pytest -v
```

A chave `LLM_API_KEY` fica no `.env` da raiz do repositório ou neste diretório. O `LLM_BASE_URL` e os modelos ficam no mesmo arquivo. Fora de `development`, `JWT_SECRET_KEY` não pode ser o valor de exemplo.
