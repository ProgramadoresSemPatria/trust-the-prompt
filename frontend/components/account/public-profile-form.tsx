"use client";

import type { AccountDraft } from "./use-account";
import { AccountFiles } from "./account-files";

export function PublicProfileForm({
  draft,
  hasCv,
  cardBusy,
  cvUploadBusy,
  cvDownloadBusy,
  onDraftChange,
  onSave,
  onCvUpload,
  onCvDownload,
  onCvRemove,
}: {
  draft: AccountDraft["card"];
  hasCv: boolean;
  cardBusy: boolean;
  cvUploadBusy: boolean;
  cvDownloadBusy: boolean;
  onDraftChange: <K extends keyof AccountDraft["card"]>(key: K, value: AccountDraft["card"][K]) => void;
  onSave: () => Promise<void>;
  onCvUpload: (file: File) => Promise<void>;
  onCvDownload: () => Promise<void>;
  onCvRemove: () => Promise<void>;
}) {
  return (
    <form className="exam-card account-public-profile-form" onSubmit={(event) => { event.preventDefault(); void onSave(); }}>
      <p className="exam-card-kicker">Presença</p>
      <h2>Como você aparece.</h2>
      <p>Quem abre o link vê só o que você publicar. O login nunca entra nessa página.</p>
      <div className="account-public-toggles">
        <label className="account-switch">
          <input type="checkbox" checked={draft.is_public} onChange={(event) => onDraftChange("is_public", event.target.checked)} />
          <i aria-hidden="true" />
          Perfil público
        </label>
        <label className="account-switch">
          <input type="checkbox" checked={draft.show_contact} onChange={(event) => onDraftChange("show_contact", event.target.checked)} />
          <i aria-hidden="true" />
          Mostrar o contato na página
        </label>
      </div>
      <div className="account-public-field-grid">
        <label className="account-public-address">
          Endereço
          <input value={draft.slug} onChange={(event) => onDraftChange("slug", event.target.value.toLowerCase())} required minLength={3} maxLength={40} />
        </label>
        <label className="account-public-contact">
          Contato público
          <input type="email" value={draft.contact_email} onChange={(event) => onDraftChange("contact_email", event.target.value)} placeholder="opcional, separado do login" />
        </label>
        <label className="account-public-github">
          GitHub
          <input value={draft.github} onChange={(event) => onDraftChange("github", event.target.value)} placeholder="usuario ou URL" />
        </label>
        <label className="account-public-linkedin">
          LinkedIn
          <input value={draft.linkedin} onChange={(event) => onDraftChange("linkedin", event.target.value)} placeholder="https://www.linkedin.com/in/..." />
        </label>
        <label className="account-public-headline">
          O que faz
          <textarea value={draft.headline} onChange={(event) => onDraftChange("headline", event.target.value)} maxLength={400} rows={3} />
        </label>
      </div>
      <AccountFiles
        hasCv={hasCv}
        uploadBusy={cvUploadBusy}
        downloadBusy={cvDownloadBusy}
        onUpload={onCvUpload}
        onDownload={onCvDownload}
        onRemove={onCvRemove}
      />
      <div className="flow-actions">
        <button className="btn btn-primary" type="submit" disabled={cardBusy}>
          {cardBusy ? "Salvando" : "Salvar perfil"}
        </button>
      </div>
    </form>
  );
}
