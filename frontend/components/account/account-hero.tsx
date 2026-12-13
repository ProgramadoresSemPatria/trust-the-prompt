"use client";

import { useEffect, useRef, useState } from "react";
import type { Profile } from "@/lib/auth";
import { PlanChip } from "@/components/plan-chip";
import { formatWhen, scoreLabel } from "./account-format";
import { AvatarControl } from "./avatar-control";
import { useActionFeedback } from "./use-action-feedback";

export function AccountHero({
  user,
  displayName,
  avatarUrl,
  avatarBusy,
  onAvatarUpload,
  onAvatarRemove,
  onCopyLink,
  editPanelOpen,
  onEditPanelToggle,
}: {
  user: Profile;
  displayName: string;
  avatarUrl: string;
  avatarBusy: boolean;
  onAvatarUpload: (file: File) => Promise<void>;
  onAvatarRemove: () => Promise<void>;
  onCopyLink: () => Promise<string | null>;
  editPanelOpen: boolean;
  onEditPanelToggle: () => void;
}) {
  const copyFeedback = useActionFeedback();
  const [privateCopyMessage, setPrivateCopyMessage] = useState(false);
  const privateCopyTimerRef = useRef<number | null>(null);
  const joined = formatWhen(user.joined_at || user.created_at);
  const stats = user.stats;
  const published = Boolean(user.card?.is_public && user.card.slug);

  useEffect(() => () => {
    if (privateCopyTimerRef.current !== null) window.clearTimeout(privateCopyTimerRef.current);
  }, []);

  function handleCopyLink() {
    if (privateCopyTimerRef.current !== null) window.clearTimeout(privateCopyTimerRef.current);
    privateCopyTimerRef.current = null;

    if (!published) {
      copyFeedback.clear();
      setPrivateCopyMessage(true);
      privateCopyTimerRef.current = window.setTimeout(() => {
        setPrivateCopyMessage(false);
        privateCopyTimerRef.current = null;
      }, 2_000);
      return;
    }

    setPrivateCopyMessage(false);
    void copyFeedback.run(onCopyLink, "Link copiado ✓", "Não foi possível copiar o link.");
  }

  return (
    <section className="account-hero">
      <div className="account-hero-top">
        <AvatarControl
          avatarUrl={avatarUrl}
          busy={avatarBusy}
          onUpload={onAvatarUpload}
        />
        <div className="account-hero-copy">
          <p className="kicker">Conta</p>
          <h1>{displayName}</h1>
          <p className="lead">{user.email || "O e-mail de login continua privado."}</p>
          <div className="account-hero-meta">
            <PlanChip plan={user.plan} />
            <span className={`account-chip${published ? " is-on" : ""}`}>{published ? "Público" : "Privado"}</span>
            {!published && privateCopyMessage ? (
              <span className="account-copy-profile-hint" role="status" aria-live="polite">É necessário tornar o perfil público para copiar o link.</span>
            ) : null}
            {user.kyc_verified === true ? <span className="account-chip is-on">Identidade verificada</span> : null}
            {joined ? <span>Entrou em {joined}</span> : null}
          </div>
          <div className="account-hero-actions">
            <a className="btn btn-line" href="/planos">Ver planos</a>
            <span className="account-local-action">
              <button
                className="btn btn-line account-copy-profile-button"
                type="button"
                aria-live="polite"
                onClick={handleCopyLink}
              >{copyFeedback.feedback?.type === "success" ? "Link copiado ✓" : "Copiar link"}</button>
              {copyFeedback.feedback?.type === "error" ? <span className="account-local-action-message is-error" aria-live="polite">{copyFeedback.feedback.message}</span> : null}
            </span>
            <button
              className="btn btn-line"
              type="button"
              aria-expanded={editPanelOpen}
              aria-controls="account-edit-panel"
              onClick={onEditPanelToggle}
            >Alterar dados</button>
            {published ? <a className="btn btn-line" href={`/u/${user.card?.slug}`}>Ver perfil</a> : null}
            {avatarUrl ? (
              <button className="btn btn-line" type="button" onClick={() => void onAvatarRemove()} disabled={avatarBusy}>
                Remover foto
              </button>
            ) : null}
          </div>
        </div>
      </div>
      <ul className="account-hero-stats">
        <li><strong>{stats?.completed ?? 0}</strong><span>Provas</span></li>
        <li><strong>{scoreLabel(stats?.average)}</strong><span>Média</span></li>
        <li><strong>{scoreLabel(stats?.highest)}</strong><span>Maior nota</span></li>
        <li><strong>{scoreLabel(stats?.lowest)}</strong><span>Menor nota</span></li>
      </ul>
    </section>
  );
}
