"use client";

import Link from "next/link";

export function KycGateNotice({
  starting,
  feedback,
  onStart,
}: {
  starting: boolean;
  feedback: string;
  onStart: () => void;
}) {
  return (
    <section className="exam-card exam-card-wide" aria-labelledby="kyc-gate-title">
      <p className="exam-card-kicker">Verificação necessária</p>
      <h2 id="kyc-gate-title">Confirme sua identidade para começar.</h2>
      <p>Para começar, verifique sua identidade. É rápido: documento e selfie, feito pela Didit; não guardamos seus documentos.</p>
      <p>Depois da verificação, a Didit retorna para sua conta. De lá, você pode voltar e escolher uma trilha.</p>
      <div className="flow-actions">
        <button className="btn btn-primary" type="button" onClick={onStart} disabled={starting}>
          {starting ? "Conectando à Didit…" : "Verificar identidade"}
        </button>
        <Link className="btn btn-line" href="/conta">Abrir conta</Link>
      </div>
      {feedback ? <p className="status" role="alert">{feedback}</p> : null}
    </section>
  );
}
