"use client";

import { Suspense, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { verifyCertificate } from "@/lib/api";

type CertificatePayload = {
  track?: string;
  name?: string;
  level?: string;
  score?: number;
  kyc_verified?: boolean;
  valid_until?: string;
  validation_confidence?: { level?: string; reasons?: string[] };
};

function VerifyScreen() {
  const params = useParams<{ id: string }>();
  const id = params?.id || "";
  const [status, setStatus] = useState("Lendo o certificado.");
  const [payload, setPayload] = useState<CertificatePayload | null>(null);
  const [valid, setValid] = useState<boolean | null>(null);

  useEffect(() => {
    if (!id) return;
    verifyCertificate(id)
      .then((data) => {
        if (data.error) {
          setStatus(data.error);
          setValid(false);
          return;
        }
        setValid(Boolean(data.valid));
        setPayload(data.payload);
        setStatus(data.valid ? "Assinatura conferida." : "A assinatura não bate.");
      })
      .catch(() => {
        setValid(false);
        setStatus("Não foi possível verificar.");
      });
  }, [id]);

  return (
    <main className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <a className="logo" href="/home">
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>
          <p>Verificação</p>
        </div>
      </header>
      <div className="wrap">
        <p className="kicker">Certificado</p>
        <h1>{valid ? "Documento válido." : valid === false ? "Documento inválido." : "Conferindo."}</h1>
        <p className="lead">{status}</p>
        {payload && (
          <section className="exam-card">
            <p className="exam-card-kicker">{payload.track}</p>
            <h2>{payload.name}</h2>
            <p>{payload.level} · {payload.score}</p>
            {typeof payload.kyc_verified === "boolean" ? (
              <p>Identidade verificada: {payload.kyc_verified ? "sim" : "não"}</p>
            ) : null}
            <section aria-label="Confiança da validação">
              <h3>Validação: {payload.validation_confidence?.level || "inconclusiva"}</h3>
              <p>Indicador separado da nota de competência.</p>
              {(payload.validation_confidence?.reasons || ["A defesa adaptativa não foi registrada nesta tentativa."]).map((reason) => <p key={reason}>{reason}</p>)}
            </section>
            <p>Válido até {payload.valid_until}</p>
          </section>
        )}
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
