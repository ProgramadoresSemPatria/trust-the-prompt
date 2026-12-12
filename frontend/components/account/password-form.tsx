"use client";

import { useState } from "react";
import { PasswordField } from "@/components/password-field";
import type { AccountFormFeedback } from "./account-format";
import { useActionFeedback } from "./use-action-feedback";

export function PasswordForm({ busy, feedback, onSave }: { busy: boolean; feedback: AccountFormFeedback; onSave: (current: string, next: string) => Promise<boolean> }) {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const saveFeedback = useActionFeedback();

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    saveFeedback.clear();
    if (await onSave(currentPassword, newPassword)) {
      setCurrentPassword("");
      setNewPassword("");
      saveFeedback.showSuccess("Senha atualizada ✓");
    }
  }

  return (
    <form className="exam-card" onSubmit={submit}>
      <p className="exam-card-kicker">Acesso</p>
      <h2>Senha</h2>
      <PasswordField label="Senha atual" value={currentPassword} onChange={setCurrentPassword} required minLength={1} />
      <PasswordField label="Senha nova" value={newPassword} onChange={setNewPassword} required minLength={8} />
      <div className="flow-actions">
        <span className="account-local-action">
          <button className="btn btn-primary account-save-password-button" type="submit" disabled={busy} aria-live="polite">
            {busy ? "Atualizando…" : saveFeedback.feedback?.type === "success" ? "Senha atualizada ✓" : "Atualizar senha"}
          </button>
          {feedback?.type === "error" ? <span className="account-local-action-message is-error" role="alert" aria-live="polite">{feedback.message}</span> : null}
        </span>
      </div>
    </form>
  );
}
