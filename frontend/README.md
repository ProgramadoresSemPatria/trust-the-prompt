# Site

Next.js da prova e da página inicial. O que o produto faz e como subir os dois processos está no [README da raiz](../README.md).

```powershell
npm install
npm run dev
```

http://localhost:3000

## Variáveis de ambiente

Configure `NEXT_PUBLIC_TURNSTILE_SITE_KEY` com a chave pública do Cloudflare Turnstile para exibir a verificação no cadastro. A chave secreta deve permanecer exclusivamente no backend. Use o arquivo `.env.example` como referência e mantenha a configuração local em `.env.local`.
