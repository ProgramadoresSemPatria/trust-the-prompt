"use client";

import { useState, type ReactNode } from "react";
import { TRACK_LABEL } from "./account-format";
import { MOCK_QR_PATTERN } from "./mock-data";

type CertificateMeta = { label: string; value: ReactNode };

export function CertificateVisual({
  id,
  track,
  level,
  description,
  validity,
  meta,
  onCopy,
}: {
  id: string;
  track?: string | null;
  level?: string | null;
  description: string;
  validity?: { valid: boolean; label?: string; statusText?: string };
  meta: CertificateMeta[];
  onCopy?: (id: string) => Promise<void>;
}) {
  const [copyFeedback, setCopyFeedback] = useState("");
  const verificationPath = `/verificar/${encodeURIComponent(id)}`;

  async function copyVerificationLink() {
    if (onCopy) {
      await onCopy(id);
      return;
    }

    const url = `${window.location.origin}${verificationPath}`;
    try {
      await navigator.clipboard.writeText(url);
      setCopyFeedback("Link de verificação copiado.");
    } catch {
      setCopyFeedback(`Não foi possível copiar. Copie este link: ${url}`);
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
          <button className="btn btn-primary" type="button" onClick={() => void copyVerificationLink()}>
            Copiar link de verificação
          </button>
          <a className="btn btn-line" href={verificationPath}>
            Verificar certificado <span aria-hidden="true">↗</span>
          </a>
        </div>
        {copyFeedback ? <p className="account-v2-copy-feedback" role="status">{copyFeedback}</p> : null}
      </article>
      <div className="account-v2-qr-wrap">
        {/* MOCK: substituir pelo QR real */}
        <div className="account-v2-qr" aria-hidden="true">
          {MOCK_QR_PATTERN.map((row, rowIndex) => [...row].map((cell, cellIndex) => (
            <span className={cell === "1" ? "is-filled" : ""} key={`${rowIndex}-${cellIndex}`} />
          )))}
        </div>
        <p className="account-v2-eyebrow">QR ilustrativo · não escaneável</p>
      </div>
    </div>
  );
}
