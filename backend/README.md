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

```bash
alembic upgrade head
pytest -v
```

A chave `GROK_API_KEY` fica no `.env` da raiz do repositório ou neste diretório. Fora de `development`, `JWT_SECRET_KEY` não pode ser o valor de exemplo.
