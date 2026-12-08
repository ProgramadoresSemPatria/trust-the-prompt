import type { Metadata } from "next";

export const metadata: Metadata = { title: "Termos de uso" };

export default function TermosPage() {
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
        <p className="kicker">Conta</p>
        <h1>Termos de uso</h1>
        <p className="lead">A conta é pessoal. A prova mede o que você faz nesta sessão, não um currículo colado de fora.</p>
        <h2>O que você aceita</h2>
        <p>Ao criar a conta você usa o site para fazer a avaliação, ver a nota e, se quiser, emitir o certificado. Não compartilhe a sessão. Não tente furar o contrato da prova.</p>
        <h2>O que a prova guarda</h2>
        <p>Quiz, códigos do debug, arquivos do laboratório, o chat da IA desta etapa, a defesa e a nota. Isso fica ligado a esta conta para retomar, corrigir e emitir certificado.</p>
        <h2>Limite</h2>
        <p>Uma prova em andamento por vez. Depois de concluir uma trilha, a mesma trilha espera 30 dias no Free e 10 dias no Membro. Desistir não gera certificado e não dispara essa espera. A trilha de estudos depois da nota é do plano Membro.</p>
      </div>
    </main>
  );
}
