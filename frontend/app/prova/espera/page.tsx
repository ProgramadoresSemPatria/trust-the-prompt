"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { AccountBar } from "@/components/account-bar";

const TRACKS: Record<string, string> = {
  fullstack: "Full Stack",
  "ai-engineer": "AI Engineer",
  ai: "AI Engineer",
  data: "Data Engineer",
};

function daysLeft(until: string) {
  const end = new Date(until).getTime();
  if (!Number.isFinite(end)) return null;
  return Math.max(1, Math.ceil((end - Date.now()) / 86_400_000));
}

function WaitScreen() {
  const params = useSearchParams();
  const area = params.get("trilha") || "";
  const until = params.get("ate") || "";
  const days = daysLeft(until);
  const label = TRACKS[area] || "esta trilha";
  const when = until
    ? new Date(until).toLocaleDateString("pt-BR", { day: "2-digit", month: "long", year: "numeric" })
    : "";

  return (
    <main className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <a className="logo" href="/home">
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>
          <AccountBar compact />
        </div>
      </header>
      <div className="wrap trail-wrap">
        <section className="trail-empty">
          <p className="kicker">Plano</p>
          <h1>Você não pode fazer outra avaliação agora.</h1>
          <p>
            O intervalo de {label} ainda não acabou.
            {days
              ? ` A próxima avaliação poderá ser feita em ${days} ${days === 1 ? "dia" : "dias"}${when ? `, em ${when}` : ""}.`
              : " A próxima avaliação libera quando o prazo do plano terminar."}
          </p>
          <div className="flow-actions">
            <a className="btn btn-primary" href="/home">
              Voltar para a home
            </a>
            <a className="btn btn-line" href="/conta#historico">
              Ver últimos resultados de exames
            </a>
          </div>
        </section>
      </div>
    </main>
  );
}

export default function EsperaPage() {
  return (
    <Suspense fallback={<main className="flow" />}>
      <WaitScreen />
    </Suspense>
  );
}
