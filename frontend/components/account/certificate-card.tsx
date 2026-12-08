"use client";

import { formatWhen, TRACK_LABEL } from "./account-format";
import type { VerifiedCertificate } from "./use-account";
import { MOCK_QR_PATTERN } from "./mock-data";

export function CertificateCard({
  certificate,
  error,
  onCopy,
}: {
  certificate: VerifiedCertificate | null;
  error: string;
  onCopy: (id: string) => Promise<void>;
}) {
  return (
    <section className="account-v2-section" id="certificado">
      <div className="account-v2-heading">
        <div><p className="account-v2-kicker">04 / Certificado</p><h2>Uma prova que acompanha você.</h2></div>
        <p>Verificável publicamente, apenas com os dados que você escolher compartilhar.</p>
      </div>
      {error ? <p className="account-v2-alert" role="alert">{error}</p> : null}
      {!certificate ? (
        <article className="account-v2-empty"><p>{error ? "Não foi possível carregar seu certificado." : "Quando você tiver um certificado, ele aparecerá aqui."}</p></article>
      ) : (
        <div className="account-v2-certificate-layout">
          <article className="account-v2-certificate">
            <div className="account-v2-certificate-title">
              <span className="account-v2-lantern" aria-hidden="true">✦</span>
              <div><p className="account-v2-eyebrow">Certificado Trust the Prompt</p><h3>{TRACK_LABEL[certificate.payload?.track || ""] || certificate.payload?.track || "Avaliação"}{certificate.payload?.level ? ` · ${certificate.payload.level}` : ""}</h3></div>
            </div>
            <div className="account-v2-validity"><span>Válido</span><small>{certificate.valid ? "Verificado agora" : "Não verificado"}</small></div>
            <p className="account-v2-cert-description">{certificate.payload?.name ? `${certificate.payload.name} concluiu a avaliação` : "Avaliação concluída"} com nota {certificate.payload?.score ?? "—"}.</p>
            <dl className="account-v2-cert-meta">
              <div><dt>Emitido em</dt><dd>{formatWhen(certificate.payload?.issued_at) || "—"}</dd></div>
              <div><dt>Válido até</dt><dd>{formatWhen(certificate.valid_until || certificate.payload?.valid_until) || "—"}</dd></div>
              <div><dt>ID do certificado</dt><dd>{certificate.id}</dd></div>
            </dl>
            <div className="account-v2-actions">
              <button className="btn btn-primary" type="button" onClick={() => void onCopy(certificate.id)}>Copiar link de verificação</button>
              <a className="btn btn-line" href={`/verificar/${certificate.id}`}>Verificar certificado <span aria-hidden="true">↗</span></a>
            </div>
          </article>
          <div className="account-v2-qr-wrap">
            <div className="account-v2-qr" aria-hidden="true">{MOCK_QR_PATTERN.map((row, rowIndex) => [...row].map((cell, cellIndex) => <span className={cell === "1" ? "is-filled" : ""} key={`${rowIndex}-${cellIndex}`} />))}</div>
            <p className="account-v2-eyebrow">QR ilustrativo · não escaneável</p>
          </div>
        </div>
      )}
    </section>
  );
}
