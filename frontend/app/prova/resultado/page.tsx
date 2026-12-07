"use client";

import { useEffect, useState } from "react";

const STEPS = [
  "Processando resultados",
  "Avaliando seus resultados",
  "Calculando resultados",
  "Juntando as fases",
  "Fechando a prova",
];

export default function ResultadoPage() {
  const [index, setIndex] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => setIndex((current) => (current + 1) % STEPS.length), 1600);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <main className="flow lab-page">
      <div className="wrap">
        <p className="kicker">Avaliação</p>
        <h1>{STEPS[index]}.</h1>
        <p className="lead">A nota ainda não sai. Esta tela só mostra o processamento.</p>
        <div className="flow-actions">
          <a className="btn btn-primary" href="/home">
            Voltar <span aria-hidden="true">→</span>
          </a>
        </div>
      </div>
    </main>
  );
}
