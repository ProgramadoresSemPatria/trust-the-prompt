# Trust the Prompt

Sistema de avaliação técnica prática e emissão de certificados verificáveis para profissionais de tecnologia.

- **Aplicação online:** https://trust-the-prompt-fhp3-three.vercel.app
- **Documentação da API (Swagger):** https://trust-the-prompt.onrender.com/docs
- **Equipe (Hackathon Borderless 2026):** Estevão Castanhar, Maria Porto, Gustavo Henrique

---

## O problema e a proposta

Avaliações tradicionais de múltipla escolha são vulneráveis ao uso indiscriminado de IA e não comprovam capacidade real de entrega. O **Trust the Prompt** avalia o candidato em um fluxo prático completo — do diagnóstico de bugs à implementação e defesa técnica do próprio código — e emite um certificado auditável criptograficamente.

### Perfis certificados

Cada certificação cobre **uma única trilha**, escolhida pelo candidato no início da avaliação junto às suas linguagens principais:

| Trilha | Escopo avaliado |
| --- | --- |
| **Full Stack Engineer** | Arquitetura web, APIs, estado, depuração e entrega ponta a ponta |
| **AI Engineer** | Contexto, modelos, prompts, avaliação, raciocínio e integração de IA |
| **Data Engineer** | Pipelines, modelagem, qualidade de dados e confiabilidade |

---

## Fluxo da avaliação

```mermaid
flowchart LR
    A["1. Quiz"] --> B["2. Debug (2 códigos)"]
    B --> C["3. Mini Projeto com IA"]
    C --> D["4. Defesa Técnica (6 perguntas)"]
    D --> E["Resultado e Certificado"]
```

1. **Quiz adaptativo:** questões geradas por IA sobre a trilha selecionada.
2. **Debug:** dois códigos com falhas de lógica (não de sintaxe), executados contra 3 testes ocultos em sandbox com limite de 3 execuções por desafio. Retorno fixo ou `print` da resposta não passa.
3. **Mini projeto (laboratório com IA):** implementação a partir de arquivo vazio em editor próprio, com assistente de IA sujeito a limite de tokens, testes ocultos e uma mudança de requisito introduzida durante a execução.
4. **Defesa técnica:** 6 perguntas abertas geradas com base nas respostas, edições de código e decisões do próprio candidato. A avaliação separa a nota técnica do indicador de **confiança da validação**.

---

## Por que uma empresa pode confiar no certificado

- **Assinatura criptográfica assimétrica (Ed25519):** cada certificado é assinado no servidor e tem sua integridade verificada por hash SHA-256 e assinatura Ed25519. A chave pública é exposta em `GET /api/v1/certificates/public-key`, permitindo auditoria independente, inclusive offline.
- **Verificação pública e PDF oficial:** todo certificado possui página pública em `/verificar/{id}` e download em PDF (`GET /api/v1/verify/{id}/pdf`) com QR Code de validação e lista de competências avaliadas (sem expor notas numéricas brutas).
- **Expiração real (180 dias):** certificados vencidos são marcados automaticamente como expirados na rota de verificação, com alertas prévios aos 30 e 7 dias do vencimento.
- **Privacidade e KYC (LGPD):** a exibição do nome público depende de consentimento explícito do titular. O backend já conta com integração opcional de verificação de identidade via **Didit KYC** (`DIDIT_ENABLED`), registrando apenas um compromisso criptográfico (`kyc_commitment`) sem armazenar documentos pessoais (CPF/RG).
- **Mecanismos anti-fraude:** testes ocultos isolados com `nonce` único por execução, defesa personalizada sobre o código entregue pelo candidato, limite de execuções e período de espera entre tentativas.

---

## Uso de IA

- **No produto:** geração dinâmica de questões, desafios de debug, briefing e mudança de requisito do laboratório, assistente de código com teto de tokens, perguntas personalizadas da defesa técnica e consolidação do parecer final. O backend usa interface **OpenAI-compatible**, aceitando OpenRouter (ex.: Claude Sonnet 5.5), Google AI Studio (Gemini) ou xAI (Grok) via variáveis de ambiente.
- **No desenvolvimento:** apoio de agentes de IA na arquitetura, revisão de segurança, escrita de testes automatizados e refatorações.

---

## Arquitetura e stack

| Camada | Tecnologias |
| --- | --- |
| **Frontend** (`frontend/`) | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS |
| **Backend** (`backend/`) | FastAPI, Python 3.12+, SQLAlchemy 2.0, Alembic, SQLite (dev) / PostgreSQL (prod) |
| **Segurança e documentos** | JWT (access + refresh com `token_version`), Argon2 (`pwdlib`), Ed25519 (`cryptography`), `fpdf2`, `qrcode` |
| **Hospedagem** | Frontend na Vercel · Backend no Render |

```text
trust-the-prompt/
├── frontend/                 # Aplicação Next.js (porta 3000)
└── backend/
    ├── src/                  # API FastAPI (auth, contas, trilhas, certificados, PDF, KYC)
    ├── assessment/           # Motor da prova (quiz, debug runner, laboratório, defesa e nota)
    ├── alembic/              # Migrações de banco de dados
    ├── infra/                # Docker Compose (PostgreSQL opcional)
    └── tests/                # Testes automatizados (pytest)
```

---

## Como rodar localmente

**Requisitos:** Python 3.12+, Node.js 20+ e uma chave de API OpenAI-compatible (OpenRouter, Google AI Studio ou xAI).

### 1. Backend (porta 8000)

```bash
cd backend
python -m venv .venv

# Linux / macOS:
source .venv/bin/activate
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env
```

Configure a chave e o provedor em `backend/.env`:

```env
# Exemplo OpenRouter (Claude Sonnet 5.5)
LLM_API_KEY=sk-or-v1-sua-chave
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=anthropic/claude-sonnet-5.5
LLM_HELPER_MODEL=anthropic/claude-sonnet-5.5

# Exemplo Google AI Studio (Gemini)
# LLM_API_KEY=sua-chave-ai-studio
# LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
# LLM_MODEL=gemini-3.5-flash-lite
```

Inicie o servidor:

```bash
uvicorn src.app.main:app --reload --port 8000
```

- Health check: http://localhost:8000/health
- Swagger: http://localhost:8000/docs

### 2. Frontend (porta 3000)

Em outro terminal:

```bash
cd frontend
npm install
npm run dev
```

Acesse http://localhost:3000. O proxy do Next.js encaminha `/api/v1/*` automaticamente para `http://localhost:8000`.

---

## Testes

```bash
cd backend
pytest -v
```

Integrações externas opcionais (CAPTCHA Turnstile, SMTP e Didit KYC) vêm desabilitadas por padrão em `backend/.env.example`, permitindo executar e testar a aplicação localmente sem credenciais adicionais.
