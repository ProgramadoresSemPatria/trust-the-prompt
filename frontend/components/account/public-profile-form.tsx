"use client";

import type { AccountDraft } from "./use-account";
import { AccountFiles } from "./account-files";
import { useActionFeedback } from "./use-action-feedback";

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
  onSave: () => Promise<string | null>;
  onCvUpload: (file: File) => Promise<void>;
  onCvDownload: () => Promise<void>;
  onCvRemove: () => Promise<void>;
}) {
  const saveFeedback = useActionFeedback();
  const siteUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim().replace(/\/+$/, "") || "";
  const addressPreview = draft.slug.toLowerCase() || "seu-endereco";
  const profilePath = `/u/${addressPreview}`;

  return (
    <form className="exam-card account-public-profile-form" onSubmit={(event) => { event.preventDefault(); void saveFeedback.run(onSave, "Perfil público atualizado.", "Não foi possível salvar o perfil."); }}>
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
          Endereço do perfil
          <input value={draft.slug} onChange={(event) => onDraftChange("slug", event.target.value.toLowerCase())} required minLength={3} maxLength={40} />
          <small className="account-public-field-hint">
            <span>Seu link: {siteUrl ? `${siteUrl}${profilePath}` : profilePath}</span>
          </small>
        </label>
        <label className="account-public-contact">
          E-mail de contato
          <input type="email" value={draft.contact_email} onChange={(event) => onDraftChange("contact_email", event.target.value)} placeholder="voce@exemplo.com" />
          <small className="account-public-field-hint">
            Opcional. Só aparece na sua página se 'Mostrar o contato na página' estiver ligado.
          </small>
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
          Descrição do perfil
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
        <button className="btn btn-primary account-save-profile-button" type="submit" disabled={cardBusy} aria-live="polite">
          {cardBusy ? "Salvando" : saveFeedback.feedback?.type === "success" ? "Perfil salvo ✓" : "Salvar perfil"}
        </button>
        {saveFeedback.feedback?.type === "error" ? <span className="account-local-action-message is-error" role="alert" aria-live="polite">{saveFeedback.feedback.message}</span> : null}
      </div>
    </form>
  );
}
