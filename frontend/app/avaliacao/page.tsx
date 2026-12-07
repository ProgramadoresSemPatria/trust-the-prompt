import { tracks } from "@/components/home/content";

export default function AvaliacaoPage() {
  return (
    <main className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <a className="logo" href="/home">
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>
          <p>Três trilhas</p>
        </div>
      </header>
      <div className="wrap pick">
        <div className="section-head">
          <p className="kicker">Escolha a avaliação</p>
          <div className="section-title">
            <h1>Por onde você começa.</h1>
            <p>Cada trilha abre a prova daquela área. Conceitos primeiro, código depois.</p>
          </div>
        </div>
        <div className="tracks">
          {tracks.map((track) => (
            <article className="track" key={track.slug}>
              <div className="track-mark" aria-hidden="true">
                {track.mark}
              </div>
              <h3>{track.name}</h3>
              <p>{track.text}</p>
              <p className="meta">{track.meta}</p>
              <a
                className="track-go"
                href={`/prova?trilha=${track.slug}`}
                onClick={(event) => {
                  event.preventDefault();
                  window.location.assign(`/prova?trilha=${track.slug}`);
                }}
              >
                Começar <span aria-hidden="true">→</span>
              </a>
            </article>
          ))}
        </div>
      </div>
    </main>
  );
}
