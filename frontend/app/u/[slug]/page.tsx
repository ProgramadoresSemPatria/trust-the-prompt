"use client";

import { Suspense, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { AccountBar } from "@/components/account-bar";
import { fetchPublicProfile, publicAvatarUrl, publicCvUrl } from "@/lib/api";

const TRACK_LABEL: Record<string, string> = {
  fullstack: "Full Stack",
  data: "Data Engineer",
  ai: "AI Engineer",
  "ai-engineer": "AI Engineer",
};

type PublicCard = {
  slug: string;
  name: string;
  headline: string;
  github: string;
  linkedin: string;
  contact_email: string;
  show_contact: boolean;
  has_avatar: boolean;
  has_cv: boolean;
  joined_at: string;
  stats: {
    completed: number;
    average: number | null;
    highest: number | null;
    lowest: number | null;
    certificates: { id: string; track: string; level?: string | null; score?: number | null }[];
  };
};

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

function allowedHost(url: string, hosts: string[]) {
  try {
    const parsed = new URL(url);
    return ["http:", "https:"].includes(parsed.protocol) && hosts.includes(parsed.hostname.toLowerCase());
  } catch {
    return false;
  }
}

function githubHref(value: string) {
  if (!value) return "";
  if (/^https?:\/\//i.test(value)) {
    return allowedHost(value, ["github.com", "www.github.com"]) ? value : "";
  }
  return `https://github.com/${value.replace(/^@/, "")}`;
}

function linkedinHref(value: string) {
  if (!value) return "";
  if (/^https?:\/\//i.test(value)) {
    return allowedHost(value, ["linkedin.com", "www.linkedin.com"]) ? value : "";
  }
  return `https://www.linkedin.com/in/${value.replace(/^@/, "")}`;
}

function PublicScreen() {
  const params = useParams<{ slug: string }>();
  const slug = params?.slug || "";
  const [card, setCard] = useState<PublicCard | null>(null);
  const [status, setStatus] = useState("Abrindo o perfil.");

  useEffect(() => {
    if (!slug) return;
    const previous = document.title;
    let alive = true;
    fetchPublicProfile(slug)
      .then((payload) => {
        if (!alive) return;
        if (payload.error) {
          setCard(null);
          setStatus(payload.error.includes("Não foi possível") ? payload.error : "Este perfil não está público.");
          document.title = "Perfil · Trust the Prompt";
          return;
        }
        setCard(payload);
        setStatus("");
        document.title = `${payload.name} · Trust the Prompt`;
      })
      .catch(() => {
        if (!alive) return;
        setCard(null);
        setStatus("Não foi possível abrir o perfil.");
        document.title = "Perfil · Trust the Prompt";
      });
    return () => {
      alive = false;
      document.title = previous;
    };
  }, [slug]);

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
        {!card && (
          <div className="exam-copy">
            <p className="kicker">Perfil</p>
            <h1>{status === "Abrindo o perfil." ? "Abrindo." : status === "Não foi possível abrir o perfil." ? "Não foi possível abrir." : "Perfil não encontrado."}</h1>
            <p className="lead">{status}</p>
          </div>
        )}
        {card && (
          <>
            <div className="exam-copy">
              <p className="kicker">Perfil público</p>
              <h1>{card.name}</h1>
              <p className="lead">{card.headline || "Candidato da Trust the Prompt."}</p>
              {card.joined_at && <p className="quiz-note">Entrou em {formatWhen(card.joined_at)}</p>}
            </div>
            <section className="exam-card">
              <p className="exam-card-kicker">Cartão</p>
              <div className="account-avatar-row">
                {card.has_avatar ? (
                  <img className="account-photo" src={publicAvatarUrl(card.slug)} alt="" />
                ) : (
                  <span className="account-photo account-photo-empty" />
                )}
                <div>
                  <h2>{card.name}</h2>
                  <p>{card.headline || "Sem descrição ainda."}</p>
                </div>
              </div>
              <ul className="profile-links">
                {githubHref(card.github) && (
                  <li>
                    <a href={githubHref(card.github)} target="_blank" rel="noreferrer">
                      GitHub
                    </a>
                  </li>
                )}
                {linkedinHref(card.linkedin) && (
                  <li>
                    <a href={linkedinHref(card.linkedin)} target="_blank" rel="noreferrer">
                      LinkedIn
                    </a>
                  </li>
                )}
                {card.show_contact && card.contact_email && (
                  <li>
                    <a href={`mailto:${card.contact_email}`}>{card.contact_email}</a>
                  </li>
                )}
                {card.has_cv && (
                  <li>
                    <a href={publicCvUrl(card.slug)}>Currículo</a>
                  </li>
                )}
              </ul>
            </section>
            <section className="exam-card">
              <p className="exam-card-kicker">Provas</p>
              <h2>Números</h2>
              <ul className="account-stats">
                <li>
                  <strong>{card.stats.completed}</strong>
                  <span>Provas concluídas</span>
                </li>
                <li>
                  <strong>{scoreLabel(card.stats.average)}</strong>
                  <span>Média</span>
                </li>
                <li>
                  <strong>{scoreLabel(card.stats.highest)}</strong>
                  <span>Maior nota</span>
                </li>
                <li>
                  <strong>{scoreLabel(card.stats.lowest)}</strong>
                  <span>Menor nota</span>
                </li>
              </ul>
            </section>
            {card.stats.certificates.length > 0 && (
              <section className="exam-card exam-card-wide">
                <p className="exam-card-kicker">Certificados</p>
                <h2>O que já foi emitido</h2>
                <ul className="account-attempts">
                  {card.stats.certificates.map((item) => (
                    <li key={item.id}>
                      <div>
                        <strong>{TRACK_LABEL[item.track] || item.track}</strong>
                        <p>
                          {item.level || "Concluída"}
                          {item.score != null ? ` · ${item.score}` : ""}
                        </p>
                      </div>
                      <a className="btn btn-line" href={`/verificar/${item.id}`}>
                        Verificar
                      </a>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </>
        )}
      </div>
    </main>
  );
}

export default function PublicProfilePage() {
  return (
    <Suspense fallback={<main className="flow" />}>
      <PublicScreen />
    </Suspense>
  );
}
