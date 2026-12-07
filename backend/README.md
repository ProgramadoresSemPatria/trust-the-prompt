A prova (quiz, debug, laboratório) fica em `assessment/` e sobe pelo site, não por este processo.

# Trust the Prompt — Backend API (FastAPI + PostgreSQL)

Backend modular da plataforma **Trust the Prompt** para avaliação técnica nas trilhas **Fullstack Engineer**, **Data Engineer** e **AI Engineer**.

## Pré-requisitos
- Python 3.12+ (testado em Python 3.14)
- PostgreSQL 15+ (local, via Docker Compose em `infra/docker-compose.yml` ou gratuito na nuvem via [Neon](https://neon.tech) / [Supabase](https://supabase.com))

## Como rodar localmente (PowerShell)

```powershell
cd backend
Copy-Item .env.example .env
# Edite .env e informe sua DATABASE_URL do PostgreSQL (opcionalmente funciona com SQLite em dev local)
.\.venv\Scripts\Activate.ps1
uvicorn src.app.main:app --reload --port 8000
```

- Documentação interativa (Swagger UI): `http://localhost:8000/docs`
- Healthcheck: `http://localhost:8000/health`

## Migrations (Alembic)

```powershell
cd backend
.\.venv\Scripts\alembic.exe revision --autogenerate -m "descricao_da_mudanca"
.\.venv\Scripts\alembic.exe upgrade head
```

## Testes Automatizados

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```
