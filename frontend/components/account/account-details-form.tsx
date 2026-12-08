"use client";

export function AccountDetailsForm({
  name,
  email,
  busy,
  onNameChange,
  onSave,
}: {
  name: string;
  email: string;
  busy: boolean;
  onNameChange: (name: string) => void;
  onSave: () => Promise<void>;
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
      </label>
      <div className="flow-actions">
        <button className="btn btn-primary" type="submit" disabled={busy}>
          {busy ? "Salvando" : "Salvar nome"}
        </button>
      </div>
    </form>
  );
}
