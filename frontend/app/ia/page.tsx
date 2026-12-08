import type { Metadata } from "next";

export const metadata: Metadata = { title: "Uso de IA" };

export default function IaPage() {
  return (
    <main className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <a className="logo" href="/home">
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>
          <a href="/entrar">Voltar</a>
        </div>
      </header>
      <div className="wrap legal-page">
        <p className="kicker">Correção</p>
        <h1>Uso de IA na prova</h1>
        <p className="lead">O modelo monta perguntas, códigos, o laboratório, a defesa e a leitura da nota. A nota fecha uma vez.</p>
        <h2>O que a IA vê</h2>
        <p>A trilha, as linguagens, o que você escreveu no quiz, no debug, no laboratório, no terminal e na defesa. Isso entra no dossiê da correção.</p>
        <h2>O assistente do laboratório</h2>
        <p>Na fase 3 há um teto de 7.000 tokens. A IA escreve o código pedido e oferece dois ou três planos seguintes. Ela não faz a prova no seu lugar nas outras fases.</p>
        <h2>O que não é automático</h2>
        <p>O debug só passa se o programa rodar e a saída bater com o exemplo. A nota dos 13 temas mistura evidência da prova com a leitura do modelo.</p>
      </div>
    </main>
  );
}
