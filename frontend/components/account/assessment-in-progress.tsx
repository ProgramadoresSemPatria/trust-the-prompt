"use client";

import type { AccountAttempt } from "./account-format";
import type { CurrentAssessment } from "./use-account";
import { TRACK_LABEL } from "./account-format";

const PHASES = ["quiz", "debug", "lab", "defense", "score", "done"];
const PHASE_LABEL: Record<string, string> = {
  quiz: "Questionário",
  debug: "Depuração",
  lab: "Laboratório",
  defense: "Projeto",
  score: "Defesa",
  done: "Concluída",
};

export function AssessmentInProgress({
  active,
  attempt,
  error,
  busy,
  onContinue,
  onAbandon,
}: {
  active: CurrentAssessment | null;
  attempt?: AccountAttempt;
  error: string;
  busy: boolean;
  onContinue: (attempt: AccountAttempt) => Promise<void>;
  onAbandon: (attempt: AccountAttempt) => Promise<void>;
}) {
  const phase = active?.phase || "quiz";
  const phaseIndex = Math.max(PHASES.indexOf(phase), 0);
  const percent = Math.round(((phaseIndex + 1) / PHASES.length) * 100);

  return (
    <section className="account-v2-section" id="avaliacao-em-andamento">
      <div className="account-v2-heading">
        <div><p className="account-v2-kicker">02 / Avaliação</p><h2>Avaliação em andamento</h2></div>
        <p>Seu progresso é salvo após cada desafio.</p>
      </div>
      {error ? <p className="account-v2-alert" role="alert">{error}</p> : null}
      {active && attempt ? (
        <article className="account-v2-assessment">
          <div className="account-v2-assessment-top">
            <div><p className="account-v2-eyebrow">Trilha escolhida</p><h3>{TRACK_LABEL[attempt.track] || attempt.track}</h3></div>
            <span className="account-v2-status">Em andamento</span>
          </div>
          <div className="account-v2-progress-copy"><span>Etapa: {PHASE_LABEL[phase] || "Avaliação"}</span><strong>{percent}%</strong></div>
          <div className="account-v2-progress" role="progressbar" aria-label="Progresso da avaliação" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}><span style={{ width: `${percent}%` }} /></div>
          <p className="account-v2-muted">Continue quando estiver pronta.</p>
          <div className="account-v2-actions">
            <button className="btn btn-primary" type="button" onClick={() => void onContinue(attempt)} disabled={busy}>{busy ? "Abrindo…" : "Continuar avaliação"} <span aria-hidden="true">→</span></button>
            <button className="btn btn-line" type="button" onClick={() => void onAbandon(attempt)} disabled={busy}>Abandonar</button>
          </div>
        </article>
      ) : (
        <article className="account-v2-empty">
          <p>{error ? "Não foi possível consultar sua avaliação agora." : "Você não tem uma avaliação em andamento."}</p>
          {!error ? <a className="btn btn-primary" href="/avaliacao">Conhecer trilhas <span aria-hidden="true">→</span></a> : null}
        </article>
      )}
    </section>
  );
}
