"use client";

import { Suspense, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { useActionFeedback } from "@/components/account/use-action-feedback";
import { formatWhen, TRACK_LABEL } from "@/components/account/account-format";
import { InternalBackButton } from "@/components/navigation/route-history";
import { verifyCertificate } from "@/lib/api";
import "@/styles/account.css";
import "@/styles/verification.css";

type CertificatePayload = {
  track?: string | null;
  name?: string | null;
  level?: string | null;
  score?: number | null;
  issued_at?: string | null;
  valid_until?: string | null;
  validation_confidence?: { level?: string | null; reasons?: string[] | null } | null;
};

type VerificationResponse = {
  valid?: boolean;
  expired?: boolean;
  signature_ok?: boolean;
  algorithm?: string | null;
  key_id?: string | null;
  public_key_pem?: string | null;
  kyc_verified?: boolean;
  payload?: CertificatePayload | null;
  payload_hash?: string | null;
  signature?: string | null;
  valid_until?: string | null;
};

type TechnicalField = { label: string; value: string };
type VerdictKind = "valid" | "expired" | "invalid" | "not-found" | "error" | "loading";

const VERDICTS: Record<Exclude<VerdictKind, "loading">, { icon: string; title: string; description: string }> = {
  valid: {
    icon: "✓",
    title: "Documento válido",
    description: "A assinatura foi conferida e o certificado está dentro do prazo de validade.",
  },
  expired: {
    icon: "◷",
    title: "Certificado expirado",
    description: "A assinatura foi conferida, mas o prazo de validade deste certificado terminou.",
  },
  invalid: {
    icon: "×",
    title: "Documento inválido",
    description: "A assinatura não confere com os dados apresentados. O documento pode ter sido alterado.",
  },
  "not-found": {
    icon: "?",
    title: "Certificado não encontrado",
    description: "Não encontramos um certificado com este identificador.",
  },
  error: {
    icon: "!",
    title: "Verificação indisponível",
    description: "Não foi possível consultar o certificado agora. Tente novamente em instantes.",
  },
};

function CheckItem({ label, value, passed, informational = false }: { label: string; value: string; passed: boolean; informational?: boolean }) {
  return (
    <li className={`verify-check${informational ? " is-informational" : passed ? " is-passed" : " is-failed"}`}>
      <span className="verify-check-icon" aria-hidden="true">{informational && !passed ? "–" : passed ? "✓" : "✗"}</span>
      <span className="verify-check-label">{label}</span>
      <strong>{value}</strong>
    </li>
  );
}

function VerifyScreen() {
  const params = useParams<{ id: string }>();
  const id = params?.id || "";
  const [response, setResponse] = useState<VerificationResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [networkError, setNetworkError] = useState(false);
  const [retry, setRetry] = useState(0);
  const copyFeedback = useActionFeedback();

  useEffect(() => {
    if (!id) {
      setLoading(false);
      setNetworkError(true);
      return;
    }
    let active = true;
    setLoading(true);
    setResponse(null);
    setNotFound(false);
    setNetworkError(false);

    verifyCertificate(id)
      .then((data) => {
        if (!active) return;
        if (data?.error) {
          if (String(data.error).toLocaleLowerCase("pt-BR").includes("certificado não encontrado")) {
            setNotFound(true);
          } else {
            setNetworkError(true);
          }
          return;
        }
        setResponse(data as VerificationResponse);
      })
      .catch(() => {
        if (active) setNetworkError(true);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [id, retry]);

  const signatureOk = response?.signature_ok === true;
  const verdict: VerdictKind = loading
    ? "loading"
    : notFound
      ? "not-found"
      : networkError
        ? "error"
        : !signatureOk
          ? "invalid"
          : response?.expired
            ? "expired"
            : response?.valid
              ? "valid"
              : "invalid";
  const verdictCopy = verdict === "loading" ? null : VERDICTS[verdict];
  const payload = response?.payload || null;
  const validUntil = response?.valid_until || payload?.valid_until;

  const technicalFields: TechnicalField[] = response ? [
    response.algorithm ? { label: "Algoritmo", value: response.algorithm } : null,
    response.key_id ? { label: "Key ID", value: response.key_id } : null,
    response.payload_hash ? { label: "Hash SHA-256", value: response.payload_hash } : null,
    response.signature ? { label: "Assinatura", value: response.signature } : null,
    response.public_key_pem ? { label: "Chave pública", value: response.public_key_pem } : null,
  ].filter((field): field is TechnicalField => field !== null) : [];

  const validationLevel = payload?.validation_confidence?.level;
  const validationReasons = payload?.validation_confidence?.reasons?.filter(Boolean) || [];

  async function copyTechnicalDetails(): Promise<string | null> {
    if (!technicalFields.length) return "Não há detalhes técnicos disponíveis para copiar.";
    try {
      await navigator.clipboard.writeText(technicalFields.map(({ label, value }) => `${label}:\n${value}`).join("\n\n"));
      return null;
    } catch {
      return "Não foi possível copiar os detalhes técnicos.";
    }
  }

  return (
    <main className="flow exam verify-page">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <div className="exam-bar-brand-group">
            <a className="logo" href="/home">
              <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
              Trust the Prompt
            </a>
            <InternalBackButton />
          </div>
          <p>Verificação pública</p>
        </div>
      </header>

      <div className="wrap verify-content">
        {loading ? (
          <section className="verify-verdict is-loading" role="status" aria-live="polite">
            <span className="verify-verdict-icon" aria-hidden="true">…</span>
            <div><p className="account-v2-kicker">Certificado</p><h1>Conferindo documento</h1><p>Validando assinatura e prazo de validade.</p></div>
          </section>
        ) : null}

        {!loading && verdictCopy ? (
          <section className={`verify-verdict is-${verdict}`} aria-labelledby="verify-verdict-title">
            <span className="verify-verdict-icon" aria-hidden="true">{verdictCopy.icon}</span>
            <div>
              <p className="account-v2-kicker">Verificação do certificado</p>
              <h1 id="verify-verdict-title">{verdictCopy.title}</h1>
              <p>{verdictCopy.description}</p>
              {verdict === "error" ? (
                <button className="btn btn-line verify-retry" type="button" onClick={() => setRetry((current) => current + 1)}>
                  Tentar novamente
                </button>
              ) : null}
            </div>
          </section>
        ) : null}

        {payload ? (
          <article className="account-v2-certificate verify-certificate-card">
            <div className="account-v2-certificate-title">
              <span className="account-v2-lantern" aria-hidden="true">✦</span>
              <div>
                <p className="account-v2-eyebrow">Certificado Trust the Prompt</p>
                <h2>{TRACK_LABEL[payload.track || ""] || payload.track || "Avaliação"}{payload.level ? ` · ${payload.level}` : ""}</h2>
              </div>
            </div>
            <div className={`account-v2-validity${verdict === "expired" ? " is-expired" : ""}`}>
              <span>{verdict === "expired" ? "Expirado" : verdict === "valid" ? "Válido" : "Assinatura inválida"}</span>
            </div>
            <p className="account-v2-cert-description">
              Concluiu a avaliação de {TRACK_LABEL[payload.track || ""] || payload.track || "sua trilha"}.
            </p>
            <dl className="account-v2-cert-meta verify-certificate-meta">
              {payload.name ? <div><dt>Nome</dt><dd>{payload.name}</dd></div> : <div><dt>Nome</dt><dd>Candidato</dd></div>}
              {typeof payload.score === "number" ? <div><dt>Nota</dt><dd>{payload.score}/100</dd></div> : null}
              {formatWhen(payload.issued_at) ? <div><dt>Emitido em</dt><dd>{formatWhen(payload.issued_at)}</dd></div> : null}
              {formatWhen(validUntil) ? <div><dt>Válido até</dt><dd>{formatWhen(validUntil)}</dd></div> : null}
            </dl>
          </article>
        ) : null}

        {response ? (
          <section className="verify-section" aria-labelledby="verify-checks-title">
            <p className="account-v2-kicker">Conferência</p>
            <h2 id="verify-checks-title">O que foi verificado</h2>
            <ul className="verify-check-list">
              <CheckItem label="Assinatura conferida" value={signatureOk ? "Sim" : "Não"} passed={signatureOk} />
              {typeof response.expired === "boolean" ? (
                <CheckItem label="Dentro da validade" value={response.expired ? "Não" : "Sim"} passed={!response.expired} />
              ) : null}
              {typeof response.kyc_verified === "boolean" ? (
                <CheckItem label="Identidade verificada" value={response.kyc_verified ? "Sim" : "Não verificada (opcional)"} passed={response.kyc_verified} informational />
              ) : null}
            </ul>
          </section>
        ) : null}

        {payload ? (
          <section className="verify-section verify-signals" aria-labelledby="verify-signals-title">
            <p className="account-v2-kicker">Leitura complementar</p>
            <h2 id="verify-signals-title">Sinais da avaliação</h2>
            {validationLevel ? <p className="verify-validation-level">Validação: <strong>{validationLevel}</strong></p> : null}
            <p className="verify-validation-help">Indica se as respostas trouxeram evidências suficientes para confirmar o nível. É um sinal complementar e não invalida a assinatura.</p>
            {validationReasons.length ? <ul>{validationReasons.map((reason, index) => <li key={`${index}-${reason}`}>{reason}</li>)}</ul> : null}
          </section>
        ) : null}

        {technicalFields.length ? (
          <details className="verify-technical">
            <summary>Detalhes técnicos</summary>
            <p className="verify-technical-help">Para conferir de forma independente, sem depender deste site: valide a assinatura com a chave pública abaixo.</p>
            <dl>
              {technicalFields.map(({ label, value }) => (
                <div key={label}><dt>{label}</dt><dd><code>{value}</code></dd></div>
              ))}
            </dl>
            <button
              className="btn btn-line verify-copy-button"
              type="button"
              aria-live="polite"
              onClick={() => void copyFeedback.run(copyTechnicalDetails, "Copiado ✓", "Não foi possível copiar os detalhes técnicos.")}
            >{copyFeedback.feedback?.type === "success" ? "Copiado ✓" : "Copiar detalhes técnicos"}</button>
            {copyFeedback.feedback?.type === "error" ? <p className="verify-copy-error" role="alert">{copyFeedback.feedback.message}</p> : null}
          </details>
        ) : null}

        {!loading && !response && !notFound && !networkError ? (
          <section className="verify-verdict is-error" role="alert"><span className="verify-verdict-icon" aria-hidden="true">!</span><div><h1>Não foi possível verificar</h1><p>O identificador do certificado está ausente ou inválido.</p></div></section>
        ) : null}

        <footer className="verify-footer">
          A verificação vale para este documento. A assinatura confirma que ele foi emitido pelo Trust the Prompt e não foi alterado.
        </footer>
      </div>
    </main>
  );
}

export default function VerifyPage() {
  return (
    <Suspense fallback={<main className="flow" />}>
      <VerifyScreen />
    </Suspense>
  );
}
