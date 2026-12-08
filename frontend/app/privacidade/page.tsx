import type { Metadata } from "next";

export const metadata: Metadata = { title: "Privacidade" };

export default function PrivacidadePage() {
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
        <p className="kicker">LGPD</p>
        <h1>Privacidade</h1>
        <p className="lead">O e-mail de login é da conta. Ele não vai para a página pública.</p>
        <h2>O que fica privado</h2>
        <p>E-mail de login, senha (só o hash), rascunhos da prova e o que você não publicou no cartão. Foto e PDF só saem em `/u/seu-nome` se o perfil estiver público.</p>
        <h2>O que pode ficar público</h2>
        <p>Nome no certificado, só com o checkbox ligado. Headline, GitHub, LinkedIn, e-mail de contato e currículo, só se você salvar o cartão como público.</p>
        <h2>Direitos</h2>
        <p>Você troca nome, senha e o cartão em `/conta`. Revogar o nome no certificado esconde o nome na página pública e tira da lista os certificados que ainda têm o nome real.</p>
      </div>
    </main>
  );
}
