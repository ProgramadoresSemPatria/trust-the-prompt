"use client";

import { Suspense, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { AccountBar } from "@/components/account-bar";
import { InternalBackButton } from "@/components/navigation/route-history";
import { CertificateVisual } from "@/components/account/certificate-visual";
import { selectPublicCertificates, type PublicCertificate } from "@/components/account/select-public-certificates";
import { fetchPublicProfile, publicAvatarUrl, publicCvUrl } from "@/lib/api";

const DEFAULT_AVATAR = "/images/brand/avatar-default.svg";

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
    certificates: PublicCertificate[];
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

  const github = card ? githubHref(card.github) : "";
  const linkedin = card ? linkedinHref(card.linkedin) : "";
  const displayedCertificates = card ? selectPublicCertificates(card.stats.certificates) : [];

  return (
    <main className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <div className="exam-bar-brand-group">
            <a className="logo" href="/home">
              <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
              Trust the Prompt
            </a>
            <InternalBackButton />
          </div>
          <AccountBar compact />
        </div>
      </header>
      <div className="wrap account-page">
        {!card && (
          <section className="account-hero">
            <div className="account-hero-copy">
              <p className="kicker">Perfil</p>
              <h1>{status === "Abrindo o perfil." ? "Abrindo." : "Perfil não encontrado."}</h1>
              <p className="lead">{status}</p>
            </div>
          </section>
        )}
        {card && (
          <>
            <section className="account-hero">
              <div className="profile-hero">
                <img
                  className="account-photo"
                  src={card.has_avatar ? publicAvatarUrl(card.slug) : DEFAULT_AVATAR}
                  alt=""
                />
                <div className="account-hero-copy">
                  <p className="kicker">Perfil público</p>
                  <h1>{card.name}</h1>
                  <p className="lead">{card.headline || "Candidato da Trust the Prompt."}</p>
                  <div className="account-hero-meta">
                    {card.joined_at ? <span>Entrou em {formatWhen(card.joined_at)}</span> : null}
                    <span>/u/{card.slug}</span>
                  </div>
                  <ul className="profile-pills">
                    {github ? (
                      <li>
                        <a href={github} target="_blank" rel="noreferrer">
                          GitHub
                        </a>
                      </li>
                    ) : null}
                    {linkedin ? (
                      <li>
                        <a href={linkedin} target="_blank" rel="noreferrer">
                          LinkedIn
                        </a>
                      </li>
                    ) : null}
                    {card.show_contact && card.contact_email ? (
                      <li>
                        <a href={`mailto:${card.contact_email}`}>{card.contact_email}</a>
                      </li>
                    ) : null}
                    {card.has_cv ? (
                      <li>
                        <a href={publicCvUrl(card.slug)}>Currículo</a>
                      </li>
                    ) : null}
                  </ul>
                </div>
              </div>
              <ul className="account-hero-stats">
                <li>
                  <strong>{card.stats.completed}</strong>
                  <span>Provas</span>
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
            {displayedCertificates.length > 0 ? (
              <section className="exam-card exam-card-wide">
                <p className="exam-card-kicker">Certificados</p>
                <h2>O que já foi emitido</h2>
                <div className="account-v2-certificate-list">
                  {displayedCertificates.map((item) => (
                    <CertificateVisual
                      key={item.id}
                      id={item.id}
                      track={item.track}
                      level={item.level}
                      description={`${card.name ? `${card.name} concluiu a avaliação` : "Avaliação concluída"} com nota ${item.score ?? "—"}.`}
                      validity={{
                        valid: item.status === "valid",
                        statusText: item.status === "expired" ? "Expirado" : "Válido",
                        label: "Verificado agora",
                      }}
                      meta={[
                        ...(formatWhen(item.issued_at) ? [{ label: "Emitido em", value: formatWhen(item.issued_at) }] : []),
                        ...(formatWhen(item.valid_until) ? [{ label: "Válido até", value: formatWhen(item.valid_until) }] : []),
                        { label: "ID do certificado", value: item.id },
                      ]}
                    />
                  ))}
                </div>
              </section>
            ) : null}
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
