"use client";

import { formatWhen } from "./account-format";
import type { VerifiedCertificate } from "./use-account";
import { CertificateVisual } from "./certificate-visual";

export function CertificateCard({
  certificates,
  error,
  loading = false,
  identityVerified = false,
  highlightedCertificateId = null,
  navigationMessage = "",
  showPdfDownload = false,
  pdfBusy = false,
  onCopy,
  onDownloadPdf,
}: {
  certificates: VerifiedCertificate[];
  error: string;
  loading?: boolean;
  identityVerified?: boolean;
  highlightedCertificateId?: string | null;
  navigationMessage?: string;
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
      {navigationMessage ? <p className="account-v2-alert" role="status">{navigationMessage}</p> : null}
      {error ? <p className="account-v2-alert" role="alert">{error}</p> : null}
      {loading ? <p className="account-v2-muted" role="status">Carregando seus certificados…</p> : certificates.length ? (
          <div className="account-v2-certificate-list account-page-certificate-list">
          {certificates.map((certificate) => (
            <CertificateVisual
              key={certificate.id}
              id={certificate.id}
              highlighted={highlightedCertificateId === certificate.id}
              track={certificate.payload?.track}
              level={certificate.payload?.level}
              description={`${certificate.payload?.name ? `${certificate.payload.name} concluiu a avaliação` : "Avaliação concluída"} com nota ${certificate.payload?.score ?? "—"}.`}
              validity={{
                valid: certificate.valid,
                statusText: certificate.valid ? "Válido" : "Expirado",
                label: certificate.valid ? "Verificado agora" : "Assinatura verificada",
              }}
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
          ))}
        </div>
      ) : (
        <article className="account-v2-empty"><p>{error ? "Não foi possível carregar seu certificado." : "Quando você tiver um certificado, ele aparecerá aqui."}</p></article>
      )}
    </section>
  );
}
