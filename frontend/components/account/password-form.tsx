"use client";

import { useState } from "react";
import { PasswordField } from "@/components/password-field";

export function PasswordForm({ busy, onSave }: { busy: boolean; onSave: (current: string, next: string) => Promise<boolean> }) {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (await onSave(currentPassword, newPassword)) {
      setCurrentPassword("");
      setNewPassword("");
    }
  }

  return (
    <form className="exam-card" onSubmit={submit}>
      <p className="exam-card-kicker">Acesso</p>
      <h2>Senha</h2>
      <PasswordField label="Senha atual" value={currentPassword} onChange={setCurrentPassword} required minLength={1} />
      <PasswordField label="Senha nova" value={newPassword} onChange={setNewPassword} required minLength={8} />
      <div className="flow-actions">
        <button className="btn btn-primary" type="submit" disabled={busy}>
          {busy ? "Salvando" : "Atualizar senha"}
        </button>
      </div>
    </form>
  );
}
