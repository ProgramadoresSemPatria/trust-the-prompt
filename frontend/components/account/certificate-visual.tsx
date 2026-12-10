import type { ReactNode } from "react";
import { TRACK_LABEL } from "./account-format";

type CertificateMeta = { label: string; value: ReactNode };

export function CertificateVisual({
  track,
  level,
  description,
  validity,
  meta,
  actions,
  aside,
}: {
  track?: string | null;
  level?: string | null;
  description: string;
  validity?: { valid: boolean; label?: string; statusText?: string };
  meta: CertificateMeta[];
  actions?: ReactNode;
  aside: ReactNode;
}) {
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
        {actions ? <div className="account-v2-actions">{actions}</div> : null}
      </article>
      {aside}
    </div>
  );
}
