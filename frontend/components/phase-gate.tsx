"use client";

import { useEffect, useState, type ReactNode } from "react";
import { AccountBar } from "@/components/account-bar";
import { NoCopy } from "@/components/no-copy";

const TIPS = [
  "Aproveita para beber um pouco de água e relaxar.",
  "Arrume a coluna.",
  "Cuidado com as pegadinhas.",
  "Leia o pedido inteiro antes de agir.",
  "Se duas alternativas parecem iguais, a diferença está no detalhe.",
];

const LOADING_KICKER = "Preparando a próxima fase com base nos seus acertos e erros";

export function PhaseGate({
  step,
  kicker,
  title,
  lead,
  points,
  accepted,
  pending,
  error,
  loadingText,
  onAgree,
  onRetry,
  children,
}: {
  step: string;
  kicker: string;
  title: string;
  lead: string;
  points: string[];
  accepted: boolean;
  pending: boolean;
  error?: string;
  loadingText: string;
  onAgree: () => void;
  onRetry?: () => void;
  children?: ReactNode;
}) {
  const [tip, setTip] = useState(0);
  const loading = accepted && pending && !error;

  useEffect(() => {
    if (!loading) return;
    const timer = window.setInterval(() => setTip((current) => (current + 1) % TIPS.length), 2800);
    return () => window.clearInterval(timer);
  }, [loading]);

  return (
    <NoCopy as="main" className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <a className="logo" href="/home">
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>
          <div className="exam-bar-meta">
            <p>{loading ? LOADING_KICKER : step}</p>
            <AccountBar compact />
          </div>
        </div>
      </header>
      {!accepted && (
        <section className="wait-stage contract-stage">
          <div className="wrap gate">
            <div className="gate-copy">
              <p className="kicker">{kicker}</p>
              <h1>{title}</h1>
              {lead ? <p className="contract-lead">{lead}</p> : null}
              <p className="contract-lead">
                Leia com calma. A próxima fase já está sendo montada. Concordar não entrega nada: só abre o que estiver pronto.
              </p>
              <ol className="contract-list">
                {points.map((point, index) => (
                  <li key={point}><strong>{String(index + 1).padStart(2, "0")}</strong>{point}</li>
                ))}
              </ol>
            </div>
            <aside className="gate-code" aria-hidden="true">
              <p>prévia</p>
              <pre>{`def entregar(pedido):
    if not pedido.prazo:
        return erro("prazo vazio")
    return ok(pedido.prazo)

# o programa roda
# o resultado mente
# leia o contrato antes`}</pre>
            </aside>
          </div>
          <button className="btn btn-primary contract-go" type="button" onClick={onAgree}>
            Concordar e continuar <span aria-hidden="true">→</span>
          </button>
        </section>
      )}
      {accepted && (
        <section className="wait-stage" aria-busy={loading}>
          {loading && <div className="wait-bar is-on" />}
          {loading && (
            <p className="wait-tip" key={tip}>
              {TIPS[tip]}
            </p>
          )}
          <div className="wrap wait-loading">
            {loading && <span className="spinner" aria-hidden="true" />}
            <p className="kicker">{kicker}</p>
            <h1>{error ? "Não deu para abrir." : `${LOADING_KICKER}.`}</h1>
            <p>{error || loadingText}</p>
            {loading && children}
            {error ? (
              <div className="flow-actions">
                <button className="btn btn-primary" type="button" onClick={onRetry || (() => window.location.reload())}>
                  Tentar de novo
                </button>
              </div>
            ) : null}
          </div>
        </section>
      )}
    </NoCopy>
  );
}
