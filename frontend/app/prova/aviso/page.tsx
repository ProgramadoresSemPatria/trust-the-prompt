"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { preloadLab } from "@/lib/lab-preload";

function Notice() {
  const router = useRouter();
  const quizId = useSearchParams().get("quiz") || "";
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (quizId) preloadLab(quizId);
  }, [quizId]);

  async function go() {
    if (!quizId || busy) return;
    setBusy(true);
    const payload = await preloadLab(quizId);
    if (payload.error) {
      setStatus(String(payload.error));
      setBusy(false);
      return;
    }
    router.replace(`/prova/projeto?quiz=${quizId}`);
  }

  return (
    <main className="flow lab-page">
      <div className="wrap">
        <section className="notice">
          <p className="kicker">Laboratório</p>
          <p className="notice-count">10.000</p>
          <h1>tokens para a IA.</h1>
          <ul>
            <li>Esse é o limite desta etapa.</li>
            <li>Cada mensagem gasta, inclusive um oi.</li>
            <li>Pense no que vai pedir antes de enviar.</li>
          </ul>
          <p className="status">{status}</p>
          <button className="btn btn-primary" type="button" onClick={go} disabled={busy || !quizId}>
            {busy ? "Abrindo" : "Entendi, estou ciente"} <span aria-hidden="true">→</span>
          </button>
        </section>
      </div>
    </main>
  );
}

export default function AvisoPage() {
  return (
    <Suspense fallback={<main className="flow"><div className="wrap"><p>Abrindo o aviso.</p></div></main>}>
      <Notice />
    </Suspense>
  );
}
