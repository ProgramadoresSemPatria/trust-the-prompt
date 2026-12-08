"use client";

import { AccountDetailsForm } from "./account-details-form";
import { PasswordForm } from "./password-form";
import type { AccountFormFeedback } from "./account-format";

export function AccountEditPanel({
  open,
  name,
  email,
  nameBusy,
  passwordBusy,
  nameFeedback,
  passwordFeedback,
  onNameChange,
  onSaveName,
  onSavePassword,
  onClose,
}: {
  open: boolean;
  name: string;
  email: string;
  nameBusy: boolean;
  passwordBusy: boolean;
  nameFeedback: AccountFormFeedback;
  passwordFeedback: AccountFormFeedback;
  onNameChange: (name: string) => void;
  onSaveName: () => Promise<boolean>;
  onSavePassword: (current: string, next: string) => Promise<boolean>;
  onClose: () => void;
}) {
  return (
    <section
      className="account-edit-panel"
      id="account-edit-panel"
      aria-labelledby="account-edit-title"
      tabIndex={-1}
      hidden={!open}
    >
      <div className="account-edit-panel-heading">
        <div><p className="exam-card-kicker">Conta</p><h2 id="account-edit-title">Alterar dados</h2></div>
        <button className="btn btn-line" type="button" onClick={onClose}>Fechar</button>
      </div>
      <div className="account-edit-panel-grid">
        <AccountDetailsForm
          name={name}
          email={email}
          busy={nameBusy}
          feedback={nameFeedback}
          onNameChange={onNameChange}
          onSave={onSaveName}
        />
        <PasswordForm busy={passwordBusy} feedback={passwordFeedback} onSave={onSavePassword} />
      </div>
    </section>
  );
}
