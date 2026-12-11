"use client";

import type { Profile } from "@/lib/auth";
import { PlanChip } from "@/components/plan-chip";
import { formatWhen, scoreLabel } from "./account-format";
import { AvatarControl } from "./avatar-control";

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
  onCopyLink: () => Promise<void>;
  editPanelOpen: boolean;
  onEditPanelToggle: () => void;
}) {
  const joined = formatWhen(user.joined_at || user.created_at);
  const stats = user.stats;
  const published = Boolean(user.card?.is_public && user.card.slug);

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
            {user.kyc_verified === true ? <span className="account-chip is-on">Identidade verificada</span> : null}
            {joined ? <span>Entrou em {joined}</span> : null}
            {user.card?.slug ? <span>/u/{user.card.slug}</span> : null}
          </div>
          <div className="account-hero-actions">
            <a className="btn btn-line" href="/planos">Ver planos</a>
            <button className="btn btn-line" type="button" onClick={() => void onCopyLink()}>Copiar link</button>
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
