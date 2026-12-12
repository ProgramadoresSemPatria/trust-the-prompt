"use client";

import { formatWhen } from "./account-format";
import type { VerifiedCertificate } from "./use-account";
import { CertificateVisual } from "./certificate-visual";

export function CertificateCard({
  certificate,
  error,
  identityVerified = false,
  showPdfDownload = false,
  pdfBusy = false,
  onCopy,
  onDownloadPdf,
}: {
  certificate: VerifiedCertificate | null;
  error: string;
  identityVerified?: boolean;
  showPdfDownload?: boolean;
  pdfBusy?: boolean;
  onCopy: (id: string, verificationUrl: string) => Promise<string | null>;
  onDownloadPdf?: (id: string) => Promise<string | null>;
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
          id={certificate.id}
          track={certificate.payload?.track}
          level={certificate.payload?.level}
          description={`${certificate.payload?.name ? `${certificate.payload.name} concluiu a avaliação` : "Avaliação concluída"} com nota ${certificate.payload?.score ?? "—"}.`}
          validity={{ valid: certificate.valid, label: certificate.valid ? "Verificado agora" : "Não verificado" }}
          identityVerified={identityVerified}
          onCopy={onCopy}
          showPdfDownload={showPdfDownload}
          pdfBusy={pdfBusy}
          onDownloadPdf={onDownloadPdf}
          meta={[
            { label: "Emitido em", value: formatWhen(certificate.payload?.issued_at) || "—" },
            { label: "Válido até", value: formatWhen(certificate.valid_until || certificate.payload?.valid_until) || "—" },
            { label: "ID do certificado", value: certificate.id },
          ]}
        />
      )}
    </section>
  );
}
