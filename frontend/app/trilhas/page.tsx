import Link from "next/link";
import { tracks } from "@/components/home/content";

export default function TrilhasPage() {
  return (
    <main className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <a className="logo" href="/home">
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>
          <Link href="/avaliacao">Começar avaliação</Link>
        </div>
      </header>
      <div className="wrap pick">
        <div className="section-head">
          <p className="kicker">As trilhas</p>
          <div className="section-title">
            <h1>O que cada prova pede.</h1>
            <p>Conceitos da área, depois cinco códigos. A trilha muda a pergunta. O formato é o mesmo.</p>
          </div>
        </div>
        <div className="trail-list">
          {tracks.map((track) => (
            <article className="trail" key={track.slug}>
              <div className="track-mark" aria-hidden="true">
                {track.mark}
              </div>
              <div>
                <p className="meta">{track.meta}</p>
                <h2>{track.name}</h2>
                <p className="trail-ask">{track.asks}</p>
                <p>{track.text}</p>
                <h3>No quiz</h3>
                <ul>
                  {track.concepts.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
                <h3>No código</h3>
                <p>{track.code}</p>
                <a
                  className="btn btn-primary"
                  href={`/prova?trilha=${track.slug}`}
                  onClick={(event) => {
                    event.preventDefault();
                    window.location.assign(`/prova?trilha=${track.slug}`);
                  }}
                >
                  Começar {track.name} <span aria-hidden="true">→</span>
                </a>
              </div>
            </article>
          ))}
        </div>
      </div>
    </main>
  );
}
