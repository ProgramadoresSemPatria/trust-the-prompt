"use client";

import type { AccountFormFeedback } from "./account-format";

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
  return (
    <form className="exam-card" onSubmit={(event) => { event.preventDefault(); void onSave(); }}>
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
        <button className="btn btn-primary" type="submit" disabled={busy}>
          {busy ? "Salvando…" : "Salvar dados"}
        </button>
      </div>
      {feedback ? <p className={`account-edit-feedback is-${feedback.type}`} role={feedback.type === "error" ? "alert" : "status"}>{feedback.message}</p> : null}
    </form>
  );
}
