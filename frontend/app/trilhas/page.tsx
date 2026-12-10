import type { Metadata } from "next";
import Link from "next/link";
import { AccountBar } from "@/components/account-bar";
import { tracks } from "@/components/home/content";

export const metadata: Metadata = { title: "Trilhas" };

const shared = [
  { n: "01", t: "10 conceitos", d: "Uma escolha em cada. A pergunta sai da trilha, não de um banco genérico." },
  { n: "02", t: "2 códigos", d: "Você escolhe até cinco linguagens. O debug reparte dois códigos entre elas." },
  { n: "03", t: "Laboratório", d: "Um cenário para montar. A ajuda tem teto de uso e para quando o limite chega." },
  { n: "04", t: "Defesa", d: "A prova lê o que você escreveu e pede o porquê daquela função, não de um tema solto." },
];

export default function TrilhasPage() {
  return (
    <main className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <a className="logo" href="/home">
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>
          <div className="exam-bar-meta">
            <Link href="/home">Voltar</Link>
            <AccountBar compact />
          </div>
        </div>
      </header>
      <div className="wrap pick">
        <div className="section-head">
          <p className="kicker">As trilhas</p>
          <div className="section-title">
            <h1>O que cada prova pede.</h1>
            <p>O formato é o mesmo nas três. Muda o domínio, a stack e o tipo de erro que a prova espera que você veja.</p>
          </div>
        </div>

        <ol className="pick-shared">
          {shared.map((item) => (
            <li key={item.n}>
              <span>{item.n}</span>
              <strong>{item.t}</strong>
              <p>{item.d}</p>
            </li>
          ))}
        </ol>

        <div className="pick-grid">
          {tracks.map((track) => (
            <article className="pick-card" key={track.slug}>
              <div className="track-top">
                <span className="track-mark">{track.mark}</span>
                <span className="track-no">{track.meta}</span>
              </div>
              <h2>{track.name}</h2>
              <p className="pick-ask">{track.asks}</p>
              <p>{track.text}</p>
              <p className="pick-stack">{track.topics}</p>
              <p className="pick-stack">{track.stack}</p>
              <h3>No quiz</h3>
              <ul>
                {track.concepts.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
              <h3>No código</h3>
              <p>{track.code}</p>
              <a className="track-go" href={`/prova?trilha=${track.slug}`}>
                Começar {track.name} <span aria-hidden="true">→</span>
              </a>
            </article>
          ))}
        </div>
      </div>
    </main>
  );
}
