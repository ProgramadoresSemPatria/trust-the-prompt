"use client";

import type { AccountFormFeedback } from "./account-format";
import { useActionFeedback } from "./use-action-feedback";

export function AccountDetailsForm({
  name,
  email,
  busy,
  feedback,
  onNameChange,
  onSave,
}: {
  name: string;
  email: string;
  busy: boolean;
  feedback: AccountFormFeedback;
  onNameChange: (name: string) => void;
  onSave: () => Promise<boolean>;
}) {
  const saveFeedback = useActionFeedback();

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    saveFeedback.clear();
    if (await onSave()) saveFeedback.showSuccess("Dados salvos ✓");
  }

  return (
    <form className="exam-card" onSubmit={(event) => void submit(event)}>
      <p className="exam-card-kicker">Dados</p>
      <h2>Conta</h2>
      <label>
        Nome
        <input value={name} onChange={(event) => onNameChange(event.target.value)} required minLength={2} />
      </label>
      <label>
        E-mail de login
        <input value={email} readOnly />
        <small>O e-mail de login não pode ser alterado por aqui.</small>
      </label>
      <div className="flow-actions">
        <span className="account-local-action">
          <button className="btn btn-primary account-save-name-button" type="submit" disabled={busy} aria-live="polite">
            {busy ? "Salvando…" : saveFeedback.feedback?.type === "success" ? "Dados salvos ✓" : "Salvar dados"}
          </button>
          {feedback?.type === "error" ? <span className="account-local-action-message is-error" role="alert" aria-live="polite">{feedback.message}</span> : null}
        </span>
      </div>
    </form>
  );
}
