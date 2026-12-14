# ✦ Trust the Prompt

> **Avaliação técnica prática e certificados criptograficamente verificáveis em que empresas podem confiar.**

[![Demo Online](https://img.shields.io/badge/Demo-Online%20na%20Vercel-000000?style=for-the-badge&logo=vercel)](https://trust-the-prompt-fhp3-three.vercel.app)
[![Backend](https://img.shields.io/badge/API-FastAPI%20%2B%20Python-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://trust-the-prompt.onrender.com/docs)
[![Frontend](https://img.shields.io/badge/Frontend-Next.js%2016%20%2B%20React%2019-111111?style=for-the-badge&logo=nextdotjs)](https://nextjs.org/)

Projeto desenvolvido para o **Hackathon Borderless 2026** por **Estevão Castanhar**, **Maria Porto** e **Gustavo Henrique**.

---

## 🎯 O Desafio

> Construir do zero um sistema que avalia profissionais de tech e emite um certificado em que uma empresa possa confiar.

Provas tradicionais de múltipla escolha são fáceis de colar com IA e não provam capacidade prática. O **Trust the Prompt** resolve isso avaliando o candidato em um fluxo prático completo — usando **IA dentro do produto** para gerar desafios personalizados, atuar como copiloto controlado no laboratório e conduzir uma **defesa técnica** sobre o próprio código entregue.

---

## 🧭 Trilhas de Certificação

O candidato escolhe **uma única trilha por certificação** (e suas linguagens principais):

| Trilha | Foco da Avaliação |
| --- | --- |
| **Full Stack Engineer** | Arquitetura web, APIs, estado, depuração e entrega ponta a ponta |
| **AI Engineer** | Contexto, modelos, prompts, avaliação, raciocínio e integração de IA |
| **Data Engineer** | Pipelines, modelagem, qualidade de dados e confiabilidade |

---

## ⚙️ Como a Avaliação Funciona (4 Etapas)

```mermaid
flowchart LR
    A["1. Quiz Adaptativo"] --> B["2. Debug Real (2 códigos)"]
    B --> C["3. Mini Projeto com IA"]
    C --> D["4. Defesa Técnica (6 perguntas)"]
    D --> E["Resultado + Certificado Verificável"]
```

1. **Quiz Adaptativo:** perguntas geradas dinamicamente por IA com base na trilha selecionada.
2. **Debug Real:** dois códigos com **erros de lógica** (não de sintaxe) validados por **3 testes ocultos** em sandbox (limite de 3 execuções por desafio; saída fixa ou `print` não passa).
3. **Mini Projeto (Laboratório com IA):** implementação do zero em editor próprio com **assistente de IA com orçamento de tokens**, testes ocultos e uma **mudança inesperada de requisito** no meio da entrega.
4. **Defesa Técnica:** 6 perguntas abertas geradas pela IA a partir das respostas, edições de código e decisões reais do candidato — medindo **confiança da validação** separadamente da nota técnica.

---

## 🔐 Por que uma Empresa Pode Confiar no Certificado?

- **Assinatura Criptográfica Assimétrica (Ed25519):** cada certificado é assinado no servidor e pode ser auditado publicamente (inclusive offline) usando a chave pública em `GET /api/v1/certificates/public-key`.
- **Verificação Pública + QR Code:** página dedicada `/verificar/{id}` e **PDF oficial** (`GET /api/v1/verify/{id}/pdf`) com QR Code verificável e competências validadas (sem expor notas numéricas brutas).
- **Validade Real (180 dias):** certificados expirados são marcados automaticamente como inválidos na verificação, com alertas preventivos aos 30 e 7 dias do vencimento.
- **Privacidade & KYC (LGPD):** nome público controlado por consentimento do usuário e integração pronta com **Didit KYC** via feature flag (`DIDIT_ENABLED`), gerando uma prova criptográfica de identidade (`kyc_commitment`) sem armazenar CPF ou RG.
- **Anti-Fraude:** testes ocultos isolados com `nonce` por execução, defesa personalizada sobre o código escrito e período de espera entre tentativas.

---

## 🤖 Uso de IA (Produto e Desenvolvimento)

- **Dentro do produto:** geração de questões, desafios de debug, briefing e mudança de escopo do laboratório, assistente com limite de tokens, perguntas personalizadas da defesa técnica e consolidação do parecer final.
- **Provedor flexível (OpenAI-compatible):** funciona com **OpenRouter (Claude Sonnet 5.5)**, **Google AI Studio (Gemini)** ou **xAI (Grok)** apenas trocando variáveis de ambiente (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`).
- **No desenvolvimento:** arquitetura, revisão de segurança, testes automatizados e refatorações assistidos por agentes de IA.

---

## 🏗️ Arquitetura e Stack

| Camada | Tecnologias |
| --- | --- |
| **Frontend** (`frontend/`) | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS |
| **Backend** (`backend/`) | FastAPI, Python 3.12+, SQLAlchemy 2.0, Alembic, SQLite (dev) / PostgreSQL (prod) |
| **Segurança & PDF** | JWT (access + refresh com `token_version`), Argon2 (`pwdlib`), Ed25519 (`cryptography`), `fpdf2`, `qrcode` |
| **Deploy** | Frontend na **Vercel** · Backend no **Render** |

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

## 🚀 Como Rodar Localmente

**Pré-requisitos:** Python 3.12+, Node.js 20+ e uma chave de API OpenAI-compatible (OpenRouter, Google AI Studio ou xAI).

### 1. Backend (porta `8000`)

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

Edite `backend/.env` e adicione sua chave de IA (exemplo com **OpenRouter / Claude Sonnet 5.5** ou **Gemini**):

```env
# Exemplo OpenRouter (Claude Sonnet 5.5)
LLM_API_KEY=sk-or-v1-sua-chave
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=anthropic/claude-sonnet-5.5
LLM_HELPER_MODEL=anthropic/claude-sonnet-5.5

# Ou Google AI Studio (Gemini)
# LLM_API_KEY=sua-chave-ai-studio
# LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
# LLM_MODEL=gemini-3.5-flash-lite
```

Inicie a API:

```bash
uvicorn src.app.main:app --reload --port 8000
```

- Health check: http://localhost:8000/health
- Documentação Swagger: http://localhost:8000/docs

### 2. Frontend (porta `3000`)

Em outro terminal:

```bash
cd frontend
npm install
npm run dev
```

Acesse http://localhost:3000 (o proxy do Next.js redireciona `/api/v1/*` automaticamente para `http://localhost:8000`).

---

## 🧪 Testes Automatizados

```bash
cd backend
pytest -v
```

*(As integrações externas como CAPTCHA Turnstile, SMTP e Didit KYC ficam desligadas por padrão em `.env.example` para que qualquer avaliador rode o projeto imediatamente sem chaves extras.)*
