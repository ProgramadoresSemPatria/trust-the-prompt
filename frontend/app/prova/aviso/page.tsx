"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { PhaseGate } from "@/components/phase-gate";
import { preloadLab } from "@/lib/lab-preload";

function Notice() {
  const router = useRouter();
  const quizId = useSearchParams().get("quiz") || "";
  const [status, setStatus] = useState("");
  const [ready, setReady] = useState(false);
  const [accepted, setAccepted] = useState(false);

  useEffect(() => {
    if (!quizId) {
      setStatus("O debug ainda não foi enviado.");
      return;
    }
    let cancel = false;
    preloadLab(quizId).then((payload) => {
      if (cancel) return;
      if (payload.error) {
        setStatus(String(payload.error));
        return;
      }
      setReady(true);
    });
    return () => {
      cancel = true;
    };
  }, [quizId]);

  useEffect(() => {
    if (accepted && ready && quizId) router.replace(`/prova/projeto?quiz=${quizId}`);
  }, [accepted, ready, quizId, router]);

  return (
    <PhaseGate
      step="Próxima fase · Laboratório"
      kicker="Laboratório"
      title="Como vai ser o mini projeto."
      lead="Enquanto você lê, o cenário está sendo montado. Concordar e continuar abre o editor."
      points={[
        "Você recebe um cenário e monta os arquivos. A IA ajuda, mas não faz a prova sozinha.",
        "O teto é de 5.000 tokens. Cada mensagem gasta, inclusive um oi. No limite, a IA para.",
        "No fim, a defesa pergunta por que você escreveu daquele jeito, olhando a função de verdade.",
      ]}
      accepted={accepted}
      pending={!ready}
      error={status}
      loadingText="O cenário está sendo montado para a sua trilha."
      onAgree={() => setAccepted(true)}
    />
  );
}

export default function AvisoPage() {
  return (
    <Suspense fallback={<main className="flow" />}>
      <Notice />
    </Suspense>
  );
}
