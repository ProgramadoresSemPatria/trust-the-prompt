"use client";

import { useEffect, useRef, useState } from "react";
import { faqs, slides, tracks } from "./content";

export function HomeLanding() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [lightHeader, setLightHeader] = useState(false);
  const [active, setActive] = useState("topo");
  const [seen, setSeen] = useState<string[]>([]);
  const [openFaq, setOpenFaq] = useState(0);
  const [chosen, setChosen] = useState<string | null>(null);
  const [score, setScore] = useState(0);
  const [progress, setProgress] = useState(0);
  const counted = useRef(false);

  useEffect(() => {
    const nodes = slides
      .map((id) => document.getElementById(id))
      .filter((node): node is HTMLElement => Boolean(node));

    const watcher = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const id = entry.target.id;
          setActive(id);
          setLightHeader(entry.target.getAttribute("data-theme") === "light");
          setSeen((current) => (current.includes(id) ? current : [...current, id]));
        });
      },
      { threshold: 0.55 },
    );

    nodes.forEach((node) => watcher.observe(node));

    const onScroll = () => {
      const max = document.documentElement.scrollHeight - window.innerHeight;
      setProgress(max > 0 ? window.scrollY / max : 0);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });

    return () => {
      watcher.disconnect();
      window.removeEventListener("scroll", onScroll);
    };
  }, []);

  useEffect(() => {
    if (!seen.includes("resultado") || counted.current) return;
    counted.current = true;
    const target = 86;
    const start = performance.now();
    let frame = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / 900);
      setScore(Math.round(target * (1 - Math.pow(1 - t, 3))));
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [seen]);

  function closeMenu() {
    setMenuOpen(false);
  }

  return (
    <>
      <div className="progress" aria-hidden="true">
        <span style={{ transform: `scaleX(${progress})` }} />
      </div>

      <header className={`header${lightHeader ? " is-light" : ""}`} id="header">
        <div className="wrap header-inner">
          <a className="logo" href="#topo">
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>

          <nav className="nav" aria-label="Seções">
            <a href="#trilhas">Trilhas</a>
            <a href="#como">Como funciona</a>
            <a href="#principios">Área do CTO</a>
          </nav>

          <div className="actions">
            <a className="entrar" href="#comecar">
              Entrar
            </a>
            <a className="btn btn-primary" href="/avaliacao">
              Começar avaliação
            </a>
            <button
              className="menu"
              type="button"
              aria-expanded={menuOpen}
              aria-controls="sheet"
              onClick={() => setMenuOpen((open) => !open)}
            >
              <span className="sr">Abrir menu</span>
              <i />
              <i />
            </button>
          </div>
        </div>
      </header>

      <div className="sheet" id="sheet" hidden={!menuOpen}>
        <a href="#trilhas" onClick={closeMenu}>
          Trilhas
        </a>
        <a href="#como" onClick={closeMenu}>
          Como funciona
        </a>
        <a href="#principios" onClick={closeMenu}>
          Área do CTO
        </a>
        <a href="#comecar" onClick={closeMenu}>
          Entrar
        </a>
        <a className="btn btn-primary" href="/avaliacao" onClick={closeMenu}>
          Começar avaliação
        </a>
      </div>

      <nav className="dots" aria-label="Slides">
        {slides.map((id) => (
          <a key={id} href={`#${id}`} className={active === id ? "is-on" : undefined}>
            <span className="sr">{id}</span>
          </a>
        ))}
      </nav>

      <main>
        <section className="slide slide-dark" id="topo" data-theme="dark">
          <div className="wrap hero">
            <div className="hero-copy">
              <p className="kicker">Avaliação técnica real</p>
              <h1>Seu talento tech, colocado à prova.</h1>
              <p className="lead">
                O que vale é o código que você escreve, o critério que você usa e a decisão que você
                sustenta. Trilha certa, desafio real, leitura clara.
              </p>
              <div className="hero-cta">
                <a className="btn btn-primary" href="/avaliacao">
                  Começar avaliação <span aria-hidden="true">→</span>
                </a>
                <a className="btn btn-ghost" href="/trilhas">
                  Conhecer trilhas <span aria-hidden="true">→</span>
                </a>
              </div>
            </div>

            <aside className="editor" aria-label="Exemplo de resposta avaliada">
              <div className="editor-top">
                <span className="dots-mini" aria-hidden="true">
                  <i />
                  <i />
                  <i />
                </span>
                <span className="file">avaliar.js</span>
                <span className="editor-label">Resposta do candidato</span>
              </div>
              <p className="editor-title">Continua. Teste. Evolui.</p>
              <pre className="code">
                <code>
                  <span className="ln">01</span> <span className="k">function</span>{" "}
                  <span className="f">avaliar</span>(resposta) {"{\n"}
                  <span className="ln">02</span>   <span className="k">const</span> testes ={" "}
                  <span className="f">rodar</span>(resposta);{"\n"}
                  <span className="ln">03</span>   <span className="k">if</span> (!testes.ok){" "}
                  <span className="k">return</span> <span className="f">revisar</span>(testes);{"\n"}
                  <span className="ln">04</span>
                  {"\n"}
                  <span className="ln">05</span>   <span className="k">const</span> criterio ={" "}
                  <span className="f">lerDecisao</span>(resposta);{"\n"}
                  <span className="ln">06</span>   <span className="k">return</span> {"{\n"}
                  <span className="ln">07</span>     clareza: criterio.nota,{"\n"}
                  <span className="ln">08</span>     proximo: criterio.passo,{"\n"}
                  <span className="ln">09</span>   {"}"};{"\n"}
                  <span className="ln">10</span> {"}"}
                </code>
              </pre>
              <p className="editor-ok">8 testes passando · clareza alta</p>
            </aside>
          </div>

          <div className="trust">
            <div className="wrap trust-row">
              <p>Código, não currículo.</p>
              <p>Correto, não decorado.</p>
              <p>Pensado, não chutado.</p>
            </div>
          </div>
        </section>

        <section className="slide slide-dark" id="trilhas" data-theme="dark">
          <div className="wrap">
            <div className="section-head">
              <p className="kicker">As trilhas técnicas</p>
              <div className="section-title">
                <h2>Três caminhos. Seu próximo nível.</h2>
                <p>Escolha o papel, encare um problema de verdade e saia sabendo onde você está.</p>
              </div>
            </div>
            <div className="tracks">
              {tracks.map((track) => (
                <article className="track" key={track.name}>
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
                      setChosen(track.name);
                      window.location.assign(`/prova?trilha=${track.slug}`);
                    }}
                  >
                    Começar trilha <span aria-hidden="true">→</span>
                  </a>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="slide slide-dark" id="como" data-theme="dark">
          <div className="wrap">
            <div className="section-head">
              <p className="kicker">Como você é avaliado</p>
              <div className="section-title">
                <h2>Mostre como você pensa. Não só o que você sabe.</h2>
                <p>Três movimentos. Uma leitura que você consegue usar no dia seguinte.</p>
              </div>
            </div>
            <ol className="steps">
              <li>
                <span className="step-no">01</span>
                <h3>Escolha sua trilha</h3>
                <p>O recorte certo para o papel que você quer ocupar. Sem prova genérica.</p>
              </li>
              <li>
                <span className="step-no">02</span>
                <h3>Encare um desafio</h3>
                <p>Um problema com critério, tempo e espaço para decidir com calma.</p>
              </li>
              <li>
                <span className="step-no">03</span>
                <h3>Enxergue sua evolução</h3>
                <p>Nota, leitura e o próximo passo, no mesmo lugar. Sem ranking opaco.</p>
              </li>
            </ol>
          </div>
        </section>

        <section
          className={`slide slide-light${seen.includes("resultado") ? " is-in" : ""}`}
          id="resultado"
          data-theme="light"
        >
          <div className="wrap result">
            <article className="score">
              <p className="score-kicker">Exemplo de leitura</p>
              <div className="score-top">
                <h3>FullStack</h3>
                <p className="score-num">{score}</p>
              </div>
              <ul className="bars">
                <li>
                  <div>
                    <span>Raciocínio</span>
                    <span>92</span>
                  </div>
                  <i>
                    <b style={{ ["--v" as string]: "92%" }} />
                  </i>
                </li>
                <li>
                  <div>
                    <span>Qualidade</span>
                    <span>84</span>
                  </div>
                  <i>
                    <b style={{ ["--v" as string]: "84%" }} />
                  </i>
                </li>
                <li>
                  <div>
                    <span>Contexto</span>
                    <span>81</span>
                  </div>
                  <i>
                    <b style={{ ["--v" as string]: "81%" }} />
                  </i>
                </li>
              </ul>
              <p className="score-foot">Pronto para o próximo nível</p>
            </article>
            <div className="result-copy">
              <p className="kicker kicker-ink">O que esse número diz</p>
              <h2>Clareza para dar o próximo passo.</h2>
              <ul className="checks">
                <li>Onde o raciocínio segurou o problema</li>
                <li>O que a entrega já sustenta sozinha</li>
                <li>Qual decisão faz sentido agora</li>
              </ul>
            </div>
          </div>
        </section>

        <section className="slide slide-light" id="principios" data-theme="light">
          <div className="wrap">
            <div className="section-head">
              <p className="kicker kicker-ink">Para o time, princípios</p>
              <div className="section-title">
                <h2>Não é sobre decorar. É sobre resolver.</h2>
                <p>
                  Uma leitura que serve para quem faz e para quem contrata. O mesmo critério dos dois
                  lados.
                </p>
              </div>
            </div>
            <div className="principles">
              <article>
                <h3>O caminho importa.</h3>
                <p>
                  A resposta certa sem o raciocínio ainda deixa o nível no escuro. A trilha mostra
                  como você chegou.
                </p>
              </article>
              <article>
                <h3>Qualidade na prática.</h3>
                <p>
                  Código que roda, se explica e aguenta o próximo requisito. Beleza sem teste não
                  entra na nota.
                </p>
              </article>
              <article>
                <h3>Decisões com contexto.</h3>
                <p>Trade-off explícito vale mais do que um palpite bonito. O critério aparece na entrega.</p>
              </article>
            </div>
          </div>
        </section>

        <section className="slide slide-light slide-last" id="comecar" data-theme="light">
          <div className="wrap faq-block">
            <div className="section-head tight">
              <p className="kicker kicker-ink">Antes de começar</p>
              <h2>Boas perguntas. Respostas diretas.</h2>
            </div>
            <div className="faq">
              {faqs.map((item, index) => {
                const open = openFaq === index;
                return (
                  <article className={`item${open ? " is-open" : ""}`} key={item.q}>
                    <h3>
                      <button
                        type="button"
                        aria-expanded={open}
                        onClick={() => setOpenFaq(open ? -1 : index)}
                      >
                        {item.q}
                        <span className="plus" aria-hidden="true" />
                      </button>
                    </h3>
                    <div className="panel">
                      <div className="panel-inner">
                        <p>{item.a}</p>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          </div>
          <div className="banner">
            <div className="wrap banner-inner">
              <div>
                <p className="kicker kicker-ink">O próximo nível pede evidência</p>
                <h2>Pronto para mostrar o que você sabe?</h2>
                {chosen ? <p className="chosen">Trilha escolhida: {chosen}.</p> : null}
              </div>
              <a className="btn btn-dark" href="/avaliacao">
                Começar avaliação <span aria-hidden="true">→</span>
              </a>
            </div>
          </div>
        </section>
      </main>
    </>
  );
}
