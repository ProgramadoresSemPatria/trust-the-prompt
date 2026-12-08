"use client";

import { useEffect, useState } from "react";
import { AccountBar } from "@/components/account-bar";
import { PasswordField } from "@/components/password-field";
import {
  abandonAssessment,
  fetchMe,
  listAssessments,
  progress,
  updateCard,
  updateConsents,
  updateMe,
  updatePassword,
  deleteAvatar,
  deleteCv,
  uploadAvatar,
  uploadCv,
} from "@/lib/api";
import { API_BASE, accessToken, currentUser, loginUrl, saveProfile, type Profile } from "@/lib/auth";
import { examPath, rememberExam } from "@/lib/exam-session";

const TRACK_LABEL: Record<string, string> = {
  fullstack: "Full Stack",
  data: "Data Engineer",
  ai: "AI Engineer",
  "ai-engineer": "AI Engineer",
};

type Attempt = {
  quiz_id: string;
  track: string;
  status: string;
  started_at?: string;
  finished_at?: string | null;
  final_score?: number | null;
  level?: string | null;
  certificate_id?: string | null;
};

function publicNameOn(user: Profile | null) {
  const rows = user?.consents?.filter((item) => item.consent_type === "PUBLIC_CERTIFICATE_NAME") || [];
  if (!rows.length) return false;
  const latest = [...rows].sort((left, right) => String(left.accepted_at).localeCompare(String(right.accepted_at))).at(-1);
  return !latest?.revoked_at;
}

function formatWhen(value?: string | null) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString("pt-BR");
}

function scoreLabel(value?: number | null) {
  if (value == null) return "—";
  return String(Math.round(value));
}

export default function ContaPage() {
  const [user, setUser] = useState<Profile | null>(null);
  const [name, setName] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [allowName, setAllowName] = useState(true);
  const [headline, setHeadline] = useState("");
  const [github, setGithub] = useState("");
  const [linkedin, setLinkedin] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [slug, setSlug] = useState("");
  const [isPublic, setIsPublic] = useState(false);
  const [showContact, setShowContact] = useState(false);
  const [avatarPreview, setAvatarPreview] = useState("");
  const [hasCv, setHasCv] = useState(false);
  const [attempts, setAttempts] = useState<Attempt[]>([]);
  const [locks, setLocks] = useState<Record<string, string>>({});
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState("");

  function applyUser(payload: Profile) {
    saveProfile(payload);
    setUser(payload);
    setName(payload.full_name);
    setAllowName(publicNameOn(payload));
    setHeadline(payload.card?.headline || "");
    setGithub(payload.card?.github || "");
    setLinkedin(payload.card?.linkedin || "");
    setContactEmail(payload.card?.contact_email || "");
    setSlug(payload.card?.slug || "");
    setIsPublic(Boolean(payload.card?.is_public));
    setShowContact(Boolean(payload.card?.show_contact));
    setHasCv(Boolean(payload.card?.has_cv));
  }

  useEffect(() => {
    if (!accessToken()) {
      window.location.href = loginUrl("/conta");
      return;
    }
    const stored = currentUser();
    if (stored) {
      applyUser(stored);
    }
    fetchMe().then((payload) => {
      if (payload.error) {
        setStatus(payload.error);
        return;
      }
      applyUser(payload);
      if (payload.card?.has_avatar) {
        fetch(`${API_BASE}/api/v1/me/avatar`, {
          headers: { Authorization: `Bearer ${accessToken()}` },
        })
          .then((response) => (response.ok ? response.blob() : null))
          .then((blob) => {
            if (blob) setAvatarPreview(URL.createObjectURL(blob));
          });
      }
    });
    listAssessments().then((payload) => {
      if (payload.error) return;
      setAttempts(payload.attempts || []);
      setLocks(payload.locks || {});
    });
  }, []);

  async function saveName(event: React.FormEvent) {
    event.preventDefault();
    setBusy("name");
    setStatus("");
    const payload = await updateMe(name);
    setBusy("");
    if (payload.error) {
      setStatus(payload.error);
      return;
    }
    applyUser(payload);
    setStatus("Nome atualizado.");
  }

  async function savePassword(event: React.FormEvent) {
    event.preventDefault();
    setBusy("password");
    setStatus("");
    const payload = await updatePassword(currentPassword, newPassword);
    setBusy("");
    if (payload.error) {
      setStatus(payload.error);
      return;
    }
    setCurrentPassword("");
    setNewPassword("");
    setStatus("Senha atualizada.");
  }

  async function saveConsent(next: boolean) {
    setAllowName(next);
    setBusy("consent");
    setStatus("");
    const payload = await updateConsents(next);
    setBusy("");
    if (payload.error) {
      setAllowName(!next);
      setStatus(payload.error);
      return;
    }
    applyUser(payload);
    setStatus(next ? "O nome entra no próximo certificado." : "Os próximos certificados saem como Candidato.");
  }

  async function savePublicCard(event: React.FormEvent) {
    event.preventDefault();
    setBusy("card");
    setStatus("");
    const payload = await updateCard({
      headline,
      github,
      linkedin,
      contact_email: contactEmail,
      slug,
      is_public: isPublic,
      show_contact: showContact,
    });
    setBusy("");
    if (payload.error) {
      setStatus(payload.error);
      return;
    }
    applyUser(payload);
    setStatus(payload.card?.is_public ? "Perfil público atualizado." : "Cartão salvo. O perfil continua privado.");
  }

  async function onAvatar(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (file.size > 2 * 1024 * 1024) {
      setStatus("A foto pode ter no máximo 2 MB.");
      return;
    }
    setBusy("avatar");
    setStatus("");
    const payload = await uploadAvatar(file);
    setBusy("");
    if (payload.error) {
      setStatus(payload.error);
      return;
    }
    applyUser(payload);
    setAvatarPreview(URL.createObjectURL(file));
    setStatus("Foto atualizada.");
  }

  async function removeAvatar() {
    setBusy("avatar");
    setStatus("");
    const payload = await deleteAvatar();
    setBusy("");
    if (payload.error) {
      setStatus(payload.error);
      return;
    }
    applyUser(payload);
    setAvatarPreview("");
    setStatus("Foto removida.");
  }

  async function onCv(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      setStatus("O PDF pode ter no máximo 5 MB.");
      return;
    }
    setBusy("cv");
    setStatus("");
    const payload = await uploadCv(file);
    setBusy("");
    if (payload.error) {
      setStatus(payload.error);
      return;
    }
    applyUser(payload);
    setStatus("Currículo enviado.");
  }

  async function removeCv() {
    setBusy("cv");
    setStatus("");
    const payload = await deleteCv();
    setBusy("");
    if (payload.error) {
      setStatus(payload.error);
      return;
    }
    applyUser(payload);
    setHasCv(false);
    setStatus("Currículo removido.");
  }

  async function downloadCv() {
    const response = await fetch(`${API_BASE}/api/v1/me/cv`, {
      headers: { Authorization: `Bearer ${accessToken()}` },
    });
    if (!response.ok) {
      setStatus("Currículo não encontrado.");
      return;
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "curriculo.pdf";
    link.click();
    URL.revokeObjectURL(url);
  }

  async function copyLink() {
    const saved = user?.card?.slug || "";
    if (!saved || !user?.card?.is_public) {
      setStatus("Publique o perfil e salve antes de copiar o link.");
      return;
    }
    if (slug !== saved) {
      setStatus("Salve o endereço novo antes de copiar o link.");
      return;
    }
    const url = `${window.location.origin}/u/${saved}`;
    try {
      await navigator.clipboard.writeText(url);
      setStatus("Link copiado.");
    } catch {
      setStatus(url);
    }
  }

  async function giveUp(attempt: Attempt) {
    if (!window.confirm("Desistir desta prova? Você pode começar outra trilha. O que já foi feito nesta tentativa não vira certificado.")) {
      return;
    }
    setBusy("abandon");
    setStatus("");
    const payload = await abandonAssessment(attempt.quiz_id);
    setBusy("");
    if (payload.error) {
      setStatus(payload.error);
      return;
    }
    const listed = await listAssessments();
    if (!listed.error) {
      setAttempts(listed.attempts || []);
      setLocks(listed.locks || {});
    }
    setStatus("Prova encerrada. Você já pode começar outra.");
  }

  async function resume(attempt: Attempt) {
    const state = await progress(attempt.quiz_id);
    if (state.error) {
      setStatus(state.error);
      return;
    }
    rememberExam(attempt.quiz_id, state.token, attempt.track);
    window.location.href = examPath(state.phase || "quiz", attempt.quiz_id, attempt.track);
  }

  const joined = formatWhen(user?.joined_at || user?.created_at);
  const stats = user?.stats;

  return (
    <main className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <a className="logo" href="/home">
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>
          <AccountBar compact />
        </div>
      </header>
      <div className="wrap account-grid">
        <div className="exam-copy">
          <p className="kicker">Conta</p>
          <h1>A prova fica nesta pessoa.</h1>
          <p className="lead">Nome, senha, o cartão público e o histórico das tentativas. O e-mail de login continua privado.</p>
          <p className="status" role="status">
            {status}
          </p>
        </div>

        <form className="exam-card" onSubmit={saveName}>
          <p className="exam-card-kicker">Dados</p>
          <h2>Quem você é</h2>
          <label>
            Nome
            <input value={name} onChange={(event) => setName(event.target.value)} required minLength={2} />
          </label>
          <label>
            E-mail de login
            <input value={user?.email || ""} readOnly />
          </label>
          {joined && <p className="quiz-note">Entrou em {joined}</p>}
          <p className="quiz-note">{user?.role === "CANDIDATE" ? "Candidato" : user?.role}</p>
          <div className="flow-actions">
            <button className="btn btn-primary" type="submit" disabled={busy === "name"}>
              {busy === "name" ? "Salvando" : "Salvar nome"}
            </button>
          </div>
        </form>

        <form className="exam-card" onSubmit={savePassword}>
          <p className="exam-card-kicker">Acesso</p>
          <h2>Trocar senha</h2>
          <PasswordField label="Senha atual" value={currentPassword} onChange={setCurrentPassword} required minLength={1} />
          <PasswordField label="Senha nova" value={newPassword} onChange={setNewPassword} required minLength={8} />
          <div className="flow-actions">
            <button className="btn btn-primary" type="submit" disabled={busy === "password"}>
              {busy === "password" ? "Salvando" : "Atualizar senha"}
            </button>
          </div>
        </form>

        <section className="exam-card">
          <p className="exam-card-kicker">Certificado</p>
          <h2>Nome público</h2>
          <p>
            <a href="/termos">Termos</a>, <a href="/privacidade">LGPD</a> e <a href="/ia">uso de IA</a> na correção são
            obrigatórios. Isto aqui só decide se o certificado e a página pública mostram o seu nome.
          </p>
          <label className="choice">
            <input
              type="checkbox"
              checked={allowName}
              onChange={(event) => void saveConsent(event.target.checked)}
              disabled={busy === "consent"}
            />
            Mostrar meu nome no próximo certificado
          </label>
        </section>

        <form className="exam-card exam-card-wide" onSubmit={savePublicCard}>
          <p className="exam-card-kicker">Perfil público</p>
          <h2>Cartão para quem abre o link</h2>
          <p>Foto, o que você faz, links e currículo. Só aparece em /u/{slug || "seu-nome"} se o perfil estiver público.</p>
          <div className="account-avatar-row">
            {avatarPreview ? <img className="account-photo" src={avatarPreview} alt="" /> : <span className="account-photo account-photo-empty" />}
            <label className="btn btn-line">
              {busy === "avatar" ? "Enviando" : "Enviar foto"}
              <input type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={(event) => void onAvatar(event)} disabled={busy === "avatar"} />
            </label>
            {avatarPreview ? (
              <button className="btn btn-line" type="button" onClick={() => void removeAvatar()} disabled={busy === "avatar"}>
                Remover foto
              </button>
            ) : null}
          </div>
          <p className="quiz-note">Jpg, png ou webp. No máximo 2 MB.</p>
          <label>
            O que faz
            <textarea value={headline} onChange={(event) => setHeadline(event.target.value)} maxLength={400} rows={4} />
          </label>
          <label>
            GitHub
            <input value={github} onChange={(event) => setGithub(event.target.value)} placeholder="usuario ou URL" />
          </label>
          <label>
            LinkedIn
            <input value={linkedin} onChange={(event) => setLinkedin(event.target.value)} placeholder="https://www.linkedin.com/in/..." />
          </label>
          <label>
            Contato público
            <input type="email" value={contactEmail} onChange={(event) => setContactEmail(event.target.value)} placeholder="opcional, separado do login" />
          </label>
          <label>
            Endereço
            <input value={slug} onChange={(event) => setSlug(event.target.value.toLowerCase())} required minLength={3} maxLength={40} />
          </label>
          <label className="choice">
            <input type="checkbox" checked={isPublic} onChange={(event) => setIsPublic(event.target.checked)} />
            Perfil público
          </label>
          <label className="choice">
            <input type="checkbox" checked={showContact} onChange={(event) => setShowContact(event.target.checked)} />
            Mostrar o contato na página
          </label>
          <div className="account-file-row">
            <label className="btn btn-line">
              {busy === "cv" ? "Enviando" : hasCv ? "Trocar currículo" : "Enviar currículo PDF"}
              <input type="file" accept="application/pdf" hidden onChange={(event) => void onCv(event)} disabled={busy === "cv"} />
            </label>
            {hasCv && (
              <>
                <button className="btn btn-line" type="button" onClick={() => void downloadCv()}>
                  Baixar PDF
                </button>
                <button className="btn btn-line" type="button" onClick={() => void removeCv()} disabled={busy === "cv"}>
                  Remover PDF
                </button>
              </>
            )}
          </div>
          <p className="quiz-note">Currículo em PDF. No máximo 5 MB.</p>
          <div className="flow-actions">
            <button className="btn btn-primary" type="submit" disabled={busy === "card"}>
              {busy === "card" ? "Salvando" : "Salvar perfil"}
            </button>
            {user?.card?.is_public && user.card.slug ? (
              <a className="btn btn-line" href={`/u/${user.card.slug}`}>
                Ver perfil
              </a>
            ) : null}
            <button className="btn btn-line" type="button" onClick={() => void copyLink()}>
              Copiar link
            </button>
          </div>
        </form>

        <section className="exam-card exam-card-wide">
          <p className="exam-card-kicker">Provas</p>
          <h2>Números desta conta</h2>
          <ul className="account-stats">
            <li>
              <strong>{stats?.completed ?? 0}</strong>
              <span>Provas concluídas</span>
            </li>
            <li>
              <strong>{scoreLabel(stats?.average)}</strong>
              <span>Média</span>
            </li>
            <li>
              <strong>{scoreLabel(stats?.highest)}</strong>
              <span>Maior nota</span>
            </li>
            <li>
              <strong>{scoreLabel(stats?.lowest)}</strong>
              <span>Menor nota</span>
            </li>
          </ul>
        </section>

        <section className="exam-card exam-card-wide">
          <p className="exam-card-kicker">Histórico</p>
          <h2>Provas desta conta</h2>
          {Object.keys(locks).length > 0 && (
            <ul className="account-locks">
              {Object.entries(locks).map(([track, when]) => (
                <li key={track}>
                  {TRACK_LABEL[track] || track}: próxima prova em {formatWhen(when)}
                </li>
              ))}
            </ul>
          )}
          {!attempts.length && <p>Nenhuma tentativa ainda.</p>}
          {attempts.length > 0 && (
            <ul className="account-attempts">
              {attempts.map((attempt) => (
                <li key={attempt.quiz_id}>
                  <div>
                    <strong>{TRACK_LABEL[attempt.track] || attempt.track}</strong>
                    <p>
                      {attempt.status === "in_progress" ? "Em andamento" : attempt.status === "abandoned" ? "Desistiu" : attempt.level || "Concluída"}
                      {attempt.final_score != null ? ` · ${attempt.final_score}` : ""}
                      {attempt.finished_at ? ` · ${formatWhen(attempt.finished_at)}` : ""}
                    </p>
                  </div>
                  <div className="flow-actions">
                    {attempt.status === "in_progress" ? (
                      <>
                        <button className="btn btn-primary" type="button" onClick={() => void resume(attempt)}>
                          Retomar
                        </button>
                        <button className="btn btn-line" type="button" onClick={() => void giveUp(attempt)} disabled={busy === "abandon"}>
                          {busy === "abandon" ? "Encerrando" : "Desistir"}
                        </button>
                      </>
                    ) : null}
                    {attempt.status === "completed" ? (
                      <a className="btn btn-line" href={`/prova/resultado?quiz=${attempt.quiz_id}`}>
                        Resultado
                      </a>
                    ) : null}
                    {attempt.certificate_id && (
                      <a className="btn btn-line" href={`/verificar/${attempt.certificate_id}`}>
                        Certificado
                      </a>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </main>
  );
}
