"use client";

export type CompetencyArea = { name: string; score: number };

export function Competencies({ areas, loading, error }: { areas: CompetencyArea[]; loading: boolean; error: string }) {
  const sorted = [...areas].sort((a, b) => b.score - a.score);
  const strengths = sorted.slice(0, 2);
  const development = [...sorted].reverse().slice(0, 2);

  return (
    <section className="account-v2-section" id="competencias">
      <div className="account-v2-heading">
        <div><p className="account-v2-kicker">03 / Competências</p><h2>Como você trabalha com IA.</h2></div>
        <p>Medido a partir de decisões e raciocínio — não de truques de prompt.</p>
      </div>
      {loading ? <p className="account-v2-muted">Carregando as competências…</p> : null}
      {error ? <p className="account-v2-alert" role="alert">{error}</p> : null}
      {!loading && !error && !sorted.length ? (
        <article className="account-v2-empty"><p>As competências aparecem aqui depois da emissão de um certificado.</p></article>
      ) : null}
      {!loading && !error && sorted.length ? (
        <div className="account-v2-competencies">
          <article className="account-v2-scores">
            <p className="account-v2-eyebrow">Seu mapa de competências</p>
            <h3>Resultado da avaliação</h3>
            <div className="account-v2-area-list">
              {sorted.map((area) => (
                <div className="account-v2-area" key={area.name}>
                  <div><span>{area.name}</span><strong>{area.score}</strong></div>
                  <div className="account-v2-progress" role="progressbar" aria-label={`${area.name}: ${area.score} de 100`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={area.score}><span style={{ width: `${Math.min(100, Math.max(0, area.score))}%` }} /></div>
                </div>
              ))}
            </div>
            <p className="account-v2-eyebrow">Dados do certificado verificado</p>
          </article>
          <div className="account-v2-insights">
            <div><p className="account-v2-kicker">Pontos fortes</p>{strengths.map((area) => <p className="account-v2-insight" key={area.name}><strong>{area.name}</strong><span>Pontuação {area.score} de 100</span></p>)}</div>
            <div><p className="account-v2-kicker">Em desenvolvimento</p>{development.map((area) => <p className="account-v2-insight" key={area.name}><strong>{area.name}</strong><span>Uma oportunidade para aprofundar esta competência.</span></p>)}</div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
