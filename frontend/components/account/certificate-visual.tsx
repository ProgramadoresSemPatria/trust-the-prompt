"use client";

import { useEffect, useState, type ReactNode } from "react";
import { QRCodeSVG } from "qrcode.react";
import { TRACK_LABEL } from "./account-format";
import { useActionFeedback } from "./use-action-feedback";

type CertificateMeta = { label: string; value: ReactNode };

export function CertificateVisual({
  id,
  track,
  level,
  description,
  validity,
  identityVerified = false,
  meta,
  onCopy,
}: {
  id: string;
  track?: string | null;
  level?: string | null;
  description: string;
  validity?: { valid: boolean; label?: string; statusText?: string };
  identityVerified?: boolean;
  meta: CertificateMeta[];
  onCopy?: (id: string, verificationUrl: string) => Promise<string | null>;
}) {
  const copyFeedback = useActionFeedback();
  const [verificationUrl, setVerificationUrl] = useState("");
  const verificationPath = `/verificar/${encodeURIComponent(id)}`;

  useEffect(() => {
    const configuredSiteUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim().replace(/\/+$/, "");
    const baseUrl = configuredSiteUrl || window.location.origin;
    setVerificationUrl(`${baseUrl}${verificationPath}`);
  }, [verificationPath]);

  async function copyVerificationLink(): Promise<string | null> {
    const configuredSiteUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim().replace(/\/+$/, "");
    const url = verificationUrl || `${configuredSiteUrl || window.location.origin}${verificationPath}`;
    if (onCopy) {
      return onCopy(id, url);
    }

    try {
      await navigator.clipboard.writeText(url);
      return null;
    } catch {
      return "Não foi possível copiar o link de verificação.";
    }
  }

  return (
    <div className="account-v2-certificate-layout">
      <article className="account-v2-certificate">
        <div className="account-v2-certificate-title">
          <span className="account-v2-lantern" aria-hidden="true">✦</span>
          <div>
            <p className="account-v2-eyebrow">Certificado Trust the Prompt</p>
            <h3>{TRACK_LABEL[track || ""] || track || "Avaliação"}{level ? ` · ${level}` : ""}</h3>
          </div>
        </div>
        {validity ? (
          <div className={`account-v2-validity${validity.statusText === "Expirado" ? " is-expired" : ""}`}>
            <span>{validity.statusText || "Válido"}</span>
            {validity.label ? <small>{validity.label}</small> : null}
          </div>
        ) : null}
        {identityVerified ? <span className="account-v2-identity-badge">Identidade verificada</span> : null}
        <p className="account-v2-cert-description">{description}</p>
        <dl className={`account-v2-cert-meta${meta.length === 1 ? " account-v2-cert-meta-single" : ""}`}>
          {meta.map((item) => (
            <div key={item.label}>
              <dt>{item.label}</dt>
              <dd>{item.value}</dd>
            </div>
          ))}
        </dl>
        <div className="account-v2-actions">
          <button
            className="btn btn-primary account-copy-certificate-button"
            type="button"
            aria-live="polite"
            onClick={() => void copyFeedback.run(copyVerificationLink, "Link copiado ✓", "Não foi possível copiar o link de verificação.")}
          >
            {copyFeedback.feedback?.type === "success" ? "Link copiado ✓" : "Copiar link de verificação"}
          </button>
          <a className="btn btn-line" href={verificationUrl || verificationPath}>
            Verificar certificado <span aria-hidden="true">↗</span>
          </a>
        </div>
        {copyFeedback.feedback?.type === "error" ? <p className="account-v2-copy-feedback is-error" aria-live="polite">{copyFeedback.feedback.message}</p> : null}
      </article>
      <div className="account-v2-qr-wrap">
        {verificationUrl ? (
          <QRCodeSVG
            className="account-v2-qr"
            value={verificationUrl}
            size={240}
            level="M"
            marginSize={4}
            bgColor="#F2E9D0"
            fgColor="#141b17"
            title="QR code para verificar o certificado"
          />
        ) : (
          <div className="account-v2-qr-placeholder" aria-hidden="true" />
        )}
        <p className="account-v2-eyebrow">Escaneie para verificar</p>
      </div>
    </div>
  );
}
