# Trust the Prompt

Prova técnica das trilhas **Full Stack**, **AI Engineer** e **Data Engineer**. A pessoa escolhe a trilha e as linguagens, responde um quiz, corrige cinco códigos, monta um mini laboratório com uma IA e defende o que escreveu.

Participantes do hackathon Bordeless 2026: Estevão Castanhar, Maria Porto, Gustavo Henrique.

## O que já funciona

1. **Quiz.** Uma chamada ao modelo gera 15 perguntas da trilha e das linguagens escolhidas, com alternativas e a resposta certa. Cada tentativa pede um conjunto novo.
2. **Debug.** Outra chamada gera cinco códigos, um de cada vez na tela. Em cima de cada um ficam a tarefa, o retorno, a assinatura, um exemplo e as regras. A correção não vem pronta.
3. **Laboratório.** A IA da prova só escreve a parte que a pessoa confirmou. O limite desta etapa é 5.000 tokens.
4. **Mudança de plano.** O mesmo código continua na tela e o pedido muda.
5. **Defesa.** Para cada função, a tela mostra o arquivo, o trecho e uma pergunta do tipo “por que assim e não de outro jeito”.
6. **Conta e trilhas.** A API em `backend/src` cuida de identidade e do catálogo das trilhas. O site em `frontend` é a prova e a página inicial.

O material das três áreas está em `backend/assessment/corpus/`, um arquivo `.md` por trilha. Cada ideia é um bloco separado por linha em branco, para o corte do banco vetorial não partir a regra no meio.

## Como está organizado

```
frontend/                 site Next.js
backend/src/              API de identidade e trilhas
backend/assessment/       prova: quiz, debug, laboratório, defesa
backend/assessment/corpus textos das três trilhas
backend/infra/            Postgres local
backend/var/              sessões e banco da tentativa (não vai para o git)
```

## Como rodar

São dois processos. Os dois na raiz do repositório, em terminais separados.

Site, em `frontend`:

```powershell
cd frontend
npm install
npm run dev
```

Abre em http://localhost:3000.

API de identidade e trilhas, em `backend`:

```powershell
cd backend
Copy-Item .env.example .env
.\.venv\Scripts\Activate.ps1
uvicorn src.app.main:app --reload --port 8000
```

Health em http://localhost:8000/health. Swagger em http://localhost:8000/docs.

A prova não tem servidor próprio. O site chama `python cli.py` dentro de `backend/assessment`. A chave do modelo fica no `.env` da raiz, na variável `GROK_API_KEY`. O uso desconta do crédito da API do Grok, em console.x.ai.

Testes da API:

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```
