"use client";

import { formatWhen } from "./account-format";
import type { VerifiedCertificate } from "./use-account";
import { MOCK_QR_PATTERN } from "./mock-data";
import { CertificateVisual } from "./certificate-visual";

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
        <CertificateVisual
          track={certificate.payload?.track}
          level={certificate.payload?.level}
          description={`${certificate.payload?.name ? `${certificate.payload.name} concluiu a avaliação` : "Avaliação concluída"} com nota ${certificate.payload?.score ?? "—"}.`}
          validity={{ valid: certificate.valid, label: certificate.valid ? "Verificado agora" : "Não verificado" }}
          meta={[
            { label: "Emitido em", value: formatWhen(certificate.payload?.issued_at) || "—" },
            { label: "Válido até", value: formatWhen(certificate.valid_until || certificate.payload?.valid_until) || "—" },
            { label: "ID do certificado", value: certificate.id },
          ]}
          actions={(
            <>
              <button className="btn btn-primary" type="button" onClick={() => void onCopy(certificate.id)}>Copiar link de verificação</button>
              <a className="btn btn-line" href={`/verificar/${certificate.id}`}>Verificar certificado <span aria-hidden="true">↗</span></a>
            </>
          )}
          aside={(
            <div className="account-v2-qr-wrap">
              <div className="account-v2-qr" aria-hidden="true">{MOCK_QR_PATTERN.map((row, rowIndex) => [...row].map((cell, cellIndex) => <span className={cell === "1" ? "is-filled" : ""} key={`${rowIndex}-${cellIndex}`} />))}</div>
              <p className="account-v2-eyebrow">QR ilustrativo · não escaneável</p>
            </div>
          )}
        />
      )}
    </section>
  );
}
