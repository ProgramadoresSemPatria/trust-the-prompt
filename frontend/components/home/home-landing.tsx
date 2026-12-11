"use client";

import { useEffect, useRef, useState } from "react";
import { AccountBar } from "@/components/account-bar";
import { API_BASE } from "@/lib/auth";
import { faqs, slides, tracks } from "./content";

export function HomeLanding() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [lightHeader, setLightHeader] = useState(false);
  const [active, setActive] = useState("topo");
  const [seen, setSeen] = useState<string[]>([]);
  const [chosen, setChosen] = useState<string | null>(null);
  const [score, setScore] = useState(0);
  const [progress, setProgress] = useState(0);
  const counted = useRef(false);

  useEffect(() => {
    void fetch(`${API_BASE}/api/v1/assessments/warmup/embedder`, {
      method: "POST",
      keepalive: true,
    }).catch(() => undefined);
  }, []);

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
            <a href="#trilhas">Tipos</a>
            <a href="#como">Como funciona</a>
            <a href="/ranking">Ranking</a>
            <a href="/trilha">Trilhas</a>
          </nav>

          <div className="actions">
            <AccountBar />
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
          Tipos
        </a>
        <a href="#como" onClick={closeMenu}>
          Como funciona
        </a>
        <a href="/ranking" onClick={closeMenu}>
          Ranking
        </a>
        <a href="/trilha" onClick={closeMenu}>
          Trilhas
        </a>
        <div onClick={closeMenu}>
          <AccountBar compact />
        </div>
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

        <section className="slide slide-dark slide-flow" id="trilhas" data-theme="dark">
          <div className="wrap">
            <div className="section-head">
              <p className="kicker">01 / Encontre seu desafio</p>
              <div className="section-title section-stack">
                <h2>Três caminhos. Seu próximo nível.</h2>
                <p>Escolha a especialidade que faz sentido para a sua jornada.</p>
              </div>
            </div>
            <div className="tracks">
              {tracks.map((track, index) => (
                <article className="track" key={track.name}>
                  <div className="track-top">
                    <span className="track-no">0{index + 1}</span>
                    <span className="track-mark" aria-hidden="true">
                      {track.mark}
                    </span>
                  </div>
                  <h3>{track.name}</h3>
                  <p>{track.text}</p>
                  <p className="meta">{track.topics}</p>
                  <p className="meta">{track.stack}</p>
                  <a
                    className="track-go"
                    href={`/prova?trilha=${track.slug}`}
                    onClick={(event) => {
                      event.preventDefault();
                      setChosen(track.name);
                      window.location.assign(`/prova?trilha=${track.slug}`);
                    }}
                  >
                    Explorar trilha <span aria-hidden="true">→</span>
                  </a>
                </article>
              ))}
            </div>
            <div className="section-head" id="como">
              <p className="kicker">02 / Do desafio à clareza</p>
              <div className="section-title">
                <h2>Mostre como você pensa. Não só o que você sabe.</h2>
                <p>Uma experiência pensada para transformar conhecimento técnico em evidências práticas.</p>
              </div>
            </div>
            <ol className="steps">
              <li>
                <span className="step-no">01</span>
                <h3>Escolha sua trilha</h3>
                <p>FullStack, AI ou Data Engineer. Comece pela sua especialidade.</p>
              </li>
              <li>
                <span className="step-no">02</span>
                <h3>Encare um desafio</h3>
                <p>Aplique seu raciocínio em problemas conectados ao dia a dia tech.</p>
              </li>
              <li>
                <span className="step-no">03</span>
                <h3>Enxergue sua evolução</h3>
                <p>Explore competências, pontos fortes e oportunidades de desenvolvimento.</p>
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
              <div className="score-kicker">
                <span>Seu mapa de competências</span>
                <span aria-hidden="true">↗</span>
              </div>
              <h3>FullStack</h3>
              <p className="score-num">
                {score}
                <small>/ 100 · visão geral</small>
              </p>
              <ul className="bars">
                <li>
                  <div>
                    <span>Resolução de problemas</span>
                    <span>92</span>
                  </div>
                  <i>
                    <b style={{ ["--v" as string]: "92%" }} />
                  </i>
                </li>
                <li>
                  <div>
                    <span>Qualidade do código</span>
                    <span>86</span>
                  </div>
                  <i>
                    <b style={{ ["--v" as string]: "86%" }} />
                  </i>
                </li>
                <li>
                  <div>
                    <span>Arquitetura</span>
                    <span>80</span>
                  </div>
                  <i>
                    <b style={{ ["--v" as string]: "80%" }} />
                  </i>
                </li>
              </ul>
              <p className="score-foot">Dados ilustrativos · exemplo de resultado</p>
            </article>
            <div className="result-copy">
              <p className="kicker kicker-ink">03 / Mais do que uma nota</p>
              <h2>Clareza para dar o próximo passo.</h2>
              <p>Entenda o que você já domina e onde vale investir energia. O resultado é o começo da sua próxima evolução.</p>
              <ul className="checks">
                <li>Competências técnicas em perspectiva</li>
                <li>Pontos fortes que merecem destaque</li>
                <li>Oportunidades para continuar evoluindo</li>
              </ul>
            </div>
          </div>
        </section>

        <section className="slide slide-dark slide-last" id="comecar" data-theme="dark">
          <div className="wrap faq-block">
            <div className="faq-layout">
              <div>
                <p className="kicker">Antes de começar</p>
                <h2>Boas perguntas. Respostas diretas.</h2>
              </div>
              <div className="faq">
                {faqs.map((item) => (
                  <article className="item" key={item.q}>
                    <h3>{item.q}</h3>
                    <p>{item.a}</p>
                  </article>
                ))}
              </div>
            </div>
          </div>
          <div className="banner" id="comecar">
            <div className="wrap banner-inner">
              <div>
                <p className="kicker">Seu próximo nível não é um cargo. É uma conquista.</p>
                <h2>Pronto para mostrar o que você sabe?</h2>
                {chosen ? <p className="chosen">Trilha escolhida: {chosen}.</p> : null}
              </div>
              <a className="btn btn-dark" href="/avaliacao">
                Escolher minha trilha <span aria-hidden="true">↗</span>
              </a>
            </div>
          </div>
        </section>
      </main>
    </>
  );
}
