# Trust the Prompt

Prova técnica das trilhas **Full Stack**, **AI Engineer** e **Data Engineer**. A pessoa cria uma conta, escolhe a trilha e as linguagens, responde um quiz, corrige dois códigos, monta um mini laboratório com uma IA e defende o que escreveu.

Participantes do hackathon Bordeless 2026: Estevão Castanhar, Maria Porto, Gustavo Henrique.

## Como o sistema funciona

Dois processos, um banco e um modelo.

1. **Site** (`frontend/`, Next.js na porta 3000). Só desenha a tela. Login, prova, conta e perfil público chamam a API.
2. **API** (`backend/`, FastAPI na porta 8000). Conta, JWT, trilhas, motor da prova, nota e certificado. O motor em `backend/assessment/` é importado pela API — não há um segundo servidor da prova.
3. **Banco.** Em desenvolvimento local o padrão é SQLite (`backend/trust_the_prompt_dev.db`). Postgres entra quando `DATABASE_URL` aponta para ele. A sessão da prova em andamento fica à parte, em `backend/var/attempts.db`.
4. **Modelo.** Quiz, debug, laboratório, defesa e nota usam um endpoint OpenAI-compatible configurável. O exemplo padrão usa Gemini (`LLM_API_KEY`, `gemini-3.5-flash-lite`); xAI Grok também pode ser configurado.

Fluxo da prova: `/entrar` → `/avaliacao` → quiz → debug → laboratório → defesa → `/prova/resultado`. A conta fica em `/conta`. O cartão público, se ligado, abre em `/u/{slug}`.

Regras que valem hoje:

- Um JWT de acesso (3 h) e um de refresh (7 dias). Sair ou trocar a senha sobe `token_version` e mata os tokens antigos.
- Uma prova `in_progress` por pessoa. **Desistir** em `/conta` libera outra trilha e não conta os 7 dias de espera.
- Debug: **Rodar** executa o arquivo. Só passa se o programa sair 0 **e** a stdout (sem o prefixo `código de saída`) for exatamente a saída esperada. Mudar o código depois de passar obriga a rodar de novo.
- A nota dos 13 temas é gerada uma vez. O log do terminal do laboratório fica no servidor. A coluna “Escala” no resultado é referência visual, não média da turma.
- Perfil público não mostra o e-mail de login. Sem consentimento de nome, o H1 vira “Candidato” e certificados com nome real saem da página.

## Como está organizado

```
frontend/                 Next.js (porta 3000)
backend/src/              FastAPI: conta, trilhas, prova, certificado
backend/assessment/       motor da prova (quiz, debug, lab, nota)
backend/assessment/corpus textos das três trilhas
backend/infra/            Postgres local (Docker), se quiser
backend/var/              SQLite da sessão da prova (não vai para o git)
```

## Como rodar no Linux

Python 3.12+, Node 20+ e dois terminais. Os comandos abaixo são da raiz do repositório.

### 1. API

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

No `.env`, deixe `APP_ENV=development` e `DATABASE_URL=sqlite:///./trust_the_prompt_dev.db` para o primeiro boot. O `backend/.env.example` já inclui o endpoint Gemini. Para usar outra cópia do modelo, configure a chave e as variáveis no `.env` da raiz **ou** no de `backend`:

```bash
LLM_API_KEY=sua-chave-do-google-ai-studio
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
LLM_MODEL=gemini-3.5-flash-lite
LLM_HELPER_MODEL=gemini-3.5-flash-lite
```

Suba a API:

```bash
source .venv/bin/activate
uvicorn src.app.main:app --reload --port 8000
```

Health: http://localhost:8000/health  
Swagger: http://localhost:8000/docs

Tabelas (opcional no SQLite local; o boot ainda cria o que faltar):

```bash
source .venv/bin/activate
alembic upgrade head
```

### 2. Site

Em outro terminal:

```bash
cd frontend
npm install
npm run dev
```

Abre em http://localhost:3000. Entre em `/entrar`, depois comece a prova. O browser chama `http://localhost:8000` direto (CORS já libera essa origem). Se a API estiver em outro endereço:

```bash
export NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

### Postgres (opcional)

```bash
cd backend/infra
docker compose up -d
```

Ajuste `DATABASE_URL` no `.env` para o Postgres e rode `alembic upgrade head`.

### Contexto compartilhado da tentativa

No início da tentativa, a recuperação busca até 10 chunks (dois por tema) e os salva na sessão. Quiz, debugger, laboratório, defesa e nota reutilizam esse contexto; o debugger gera dois códigos na hora (um chamada LLM por desafio), com validação em sandbox.

### Testes da API

```bash
cd backend
source .venv/bin/activate
pytest -v
```

Em produção (`APP_ENV` diferente de `development`) a API recusa o `JWT_SECRET_KEY` padrão. Troque por um segredo com pelo menos 32 caracteres.

O uso da API do modelo pode consumir créditos do provedor configurado. Para Gemini, confira uso e cobrança no [Google AI Studio](https://aistudio.google.com/).
