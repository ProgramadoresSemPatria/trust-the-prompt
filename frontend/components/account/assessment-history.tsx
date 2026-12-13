"use client";

import { TRACK_LABEL, formatWhen, type AccountAttempt } from "./account-format";

export function AssessmentHistory({
  attempts,
  locks,
  error,
  historyBusy,
  abandonBusy,
  onRetry,
  onResume,
  onAbandon,
  onShowCertificate,
}: {
  attempts: AccountAttempt[];
  locks: Record<string, string>;
  error: string;
  historyBusy: boolean;
  abandonBusy: boolean;
  onRetry: () => Promise<void>;
  onResume: (attempt: AccountAttempt) => Promise<void>;
  onAbandon: (attempt: AccountAttempt) => Promise<void>;
  onShowCertificate: (certificateId: string) => void;
}) {
  const lockDatesByAttemptId = new Map<string, string>();
  const attachedLockTracks = new Set<string>();
  for (const [track, date] of Object.entries(locks)) {
    const latestAttempt = attempts
      .filter((attempt) => attempt.track === track)
      .sort((a, b) => {
        const dateA = Date.parse(a.finished_at || a.started_at || "") || 0;
        const dateB = Date.parse(b.finished_at || b.started_at || "") || 0;
        return dateB - dateA;
      })[0];
    if (latestAttempt) {
      lockDatesByAttemptId.set(latestAttempt.quiz_id, date);
      attachedLockTracks.add(track);
    }
  }
  const unattachedLocks = Object.entries(locks).filter(([track]) => !attachedLockTracks.has(track));

  return (
    <section className="exam-card exam-card-wide">
      <p className="exam-card-kicker">Histórico</p>
      <h2>Provas desta conta</h2>
      {error ? (
        <p className="account-history-error" role="alert">
          {error} <button className="btn btn-line" type="button" onClick={() => void onRetry()} disabled={historyBusy}>{historyBusy ? "Carregando" : "Tentar novamente"}</button>
        </p>
      ) : null}
      {unattachedLocks.length > 0 && (
        <ul className="account-history-locks" aria-label="Disponibilidade de novas tentativas">
          {unattachedLocks.map(([track, when]) => (
            <li key={track}>
              <span>{TRACK_LABEL[track] || track}</span>
              <strong>Nova tentativa em {formatWhen(when)}</strong>
            </li>
          ))}
        </ul>
      )}
      {!attempts.length && !error ? <p>Nenhuma tentativa ainda.</p> : null}
      {attempts.length > 0 && (
        <ul className="account-attempts">
          {attempts.map((attempt) => {
            const certificateId = attempt.certificate_id;
            const status = attempt.status === "in_progress"
              ? { label: "Em andamento", icon: "◷", className: "is-progress" }
              : attempt.status === "abandoned"
                ? { label: "Desistiu", icon: "—", className: "is-neutral" }
                : { label: "Concluída", icon: "✓", className: "is-complete" };
            return <li key={attempt.quiz_id}>
              <div className="account-attempt-summary">
                <div className="account-attempt-heading">
                  <strong>{TRACK_LABEL[attempt.track] || attempt.track}</strong>
                  <span className={`account-attempt-status ${status.className}`}>
                    <span aria-hidden="true">{status.icon}</span>{status.label}
                  </span>
                </div>
                <p className="account-attempt-details">
                  {attempt.level ? <span>{attempt.level}</span> : null}
                  {attempt.final_score != null ? <span>Nota {attempt.final_score}/100</span> : null}
                  {attempt.finished_at ? <span>{formatWhen(attempt.finished_at)}</span> : null}
                </p>
                {lockDatesByAttemptId.has(attempt.quiz_id) ? (
                  <p className="account-attempt-next-date">Nova tentativa em {formatWhen(lockDatesByAttemptId.get(attempt.quiz_id))}</p>
                ) : null}
              </div>
              <div className="flow-actions account-attempt-actions">
                {attempt.status === "in_progress" ? (
                  <>
                    <button className="btn btn-primary" type="button" onClick={() => void onResume(attempt)}>Retomar</button>
                    <button className="btn btn-line" type="button" onClick={() => void onAbandon(attempt)} disabled={abandonBusy}>
                      {abandonBusy ? "Encerrando" : "Desistir"}
                    </button>
                  </>
                ) : null}
                {attempt.status === "completed" ? (
                  <a className="btn btn-line" href={`/prova/resultado?quiz=${attempt.quiz_id}`}>Resultado</a>
                ) : null}
                {certificateId ? (
                  <button className="btn btn-line" type="button" onClick={() => onShowCertificate(certificateId)}>Certificado</button>
                ) : null}
              </div>
            </li>
          })}
        </ul>
      )}
    </section>
  );
}
