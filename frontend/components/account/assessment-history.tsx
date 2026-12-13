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
  return (
    <section className="exam-card exam-card-wide">
      <p className="exam-card-kicker">Histórico</p>
      <h2>Provas desta conta</h2>
      {error ? (
        <p className="account-history-error" role="alert">
          {error} <button className="btn btn-line" type="button" onClick={() => void onRetry()} disabled={historyBusy}>{historyBusy ? "Carregando" : "Tentar novamente"}</button>
        </p>
      ) : null}
      {Object.keys(locks).length > 0 && (
        <ul className="account-locks">
          {Object.entries(locks).map(([track, when]) => (
            <li key={track}>{TRACK_LABEL[track] || track}: próxima prova em {formatWhen(when)}</li>
          ))}
        </ul>
      )}
      {!attempts.length && !error ? <p>Nenhuma tentativa ainda.</p> : null}
      {attempts.length > 0 && (
        <ul className="account-attempts">
          {attempts.map((attempt) => {
            const certificateId = attempt.certificate_id;
            return <li key={attempt.quiz_id}>
              <div>
                <strong>{TRACK_LABEL[attempt.track] || attempt.track}</strong>
                <p>
                  {attempt.status === "in_progress" ? "Em andamento" : attempt.status === "abandoned" ? "Desistiu" : attempt.level || "Concluída"}
                  {attempt.final_score != null ? ` · ${attempt.final_score}` : ""}
                  {attempt.finished_at ? ` · ${formatWhen(attempt.finished_at)}` : ""}
                </p>
              </div>
              <div className="flow-actions">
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
