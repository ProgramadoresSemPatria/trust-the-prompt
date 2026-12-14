"use client";

import type { AccountAttempt } from "./account-format";
import type { CurrentAssessment } from "./use-account";
import { TRACK_LABEL } from "./account-format";
import { useEffect, useRef, useState } from "react";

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
  const [attemptToAbandon, setAttemptToAbandon] = useState<AccountAttempt | null>(null);
  const abandonButtonRef = useRef<HTMLButtonElement>(null);
  const cancelButtonRef = useRef<HTMLButtonElement>(null);
  const dialogWasOpenRef = useRef(false);
  const phase = active?.phase || "quiz";
  const phaseIndex = Math.max(PHASES.indexOf(phase), 0);
  const percent = Math.round(((phaseIndex + 1) / PHASES.length) * 100);

  useEffect(() => {
    if (attemptToAbandon) {
      dialogWasOpenRef.current = true;
      cancelButtonRef.current?.focus();
    } else if (dialogWasOpenRef.current) {
      dialogWasOpenRef.current = false;
      abandonButtonRef.current?.focus();
    }
  }, [attemptToAbandon]);

  useEffect(() => {
    if (!attemptToAbandon) return;
    const body = document.body;
    const root = document.documentElement;
    const previousBodyOverflow = body.style.overflow;
    const previousRootOverflow = root.style.overflow;
    const previousBodyPaddingRight = body.style.paddingRight;
    const scrollbarWidth = window.innerWidth - root.clientWidth;

    body.style.overflow = "hidden";
    root.style.overflow = "hidden";
    if (scrollbarWidth > 0) body.style.paddingRight = `${scrollbarWidth}px`;

    return () => {
      body.style.overflow = previousBodyOverflow;
      root.style.overflow = previousRootOverflow;
      body.style.paddingRight = previousBodyPaddingRight;
    };
  }, [attemptToAbandon]);

  async function confirmAbandon() {
    if (!attemptToAbandon || busy) return;
    await onAbandon(attemptToAbandon);
    setAttemptToAbandon(null);
  }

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
            <button ref={abandonButtonRef} className="btn btn-line" type="button" onClick={() => setAttemptToAbandon(attempt)} disabled={busy}>Abandonar</button>
          </div>
        </article>
      ) : (
        <article className="account-v2-empty">
          <p>{error ? "Não foi possível consultar sua avaliação agora." : "Você não tem uma avaliação em andamento."}</p>
          {!error ? <a className="btn btn-primary" href="/avaliacao">Conhecer trilhas <span aria-hidden="true">→</span></a> : null}
        </article>
      )}
      {attemptToAbandon ? (
        <div
          className="account-confirm-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !busy) setAttemptToAbandon(null);
          }}
        >
          <section
            className="account-confirm-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="abandon-assessment-title"
            aria-describedby="abandon-assessment-description"
            onKeyDown={(event) => {
              if (event.key === "Escape" && !busy) {
                event.preventDefault();
                setAttemptToAbandon(null);
              }
              if (event.key === "Tab") {
                const controls = event.currentTarget.querySelectorAll<HTMLButtonElement>("button:not(:disabled)");
                const first = controls[0];
                const last = controls[controls.length - 1];
                if (event.shiftKey && document.activeElement === first) {
                  event.preventDefault();
                  last?.focus();
                } else if (!event.shiftKey && document.activeElement === last) {
                  event.preventDefault();
                  first?.focus();
                }
              }
            }}
          >
            <p className="account-v2-kicker">Confirmação</p>
            <h2 id="abandon-assessment-title">Abandonar esta avaliação?</h2>
            <p id="abandon-assessment-description">
              A tentativa será encerrada e não gerará um certificado. Você poderá iniciar outra trilha depois.
            </p>
            <div className="account-confirm-actions">
              <button
                ref={cancelButtonRef}
                className="btn btn-line"
                type="button"
                onClick={() => setAttemptToAbandon(null)}
                disabled={busy}
              >Cancelar</button>
              <button
                className="btn btn-primary"
                type="button"
                onClick={() => void confirmAbandon()}
                disabled={busy}
              >{busy ? "Abandonando…" : "Abandonar prova"}</button>
            </div>
          </section>
        </div>
      ) : null}
    </section>
  );
}
