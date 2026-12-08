"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { NoCopy } from "@/components/no-copy";
import { PhaseGate } from "@/components/phase-gate";
import { preloadLab } from "@/lib/lab-preload";
import { userId } from "@/lib/user-id";

type Task = {
  id: string;
  language: string;
  filename: string;
  symptom: string;
  code: string;
  ask?: string;
  signature?: string;
  returns?: string;
  example?: string;
  rules?: string[];
};

function DebugScreen() {
  const router = useRouter();
  const params = useSearchParams();
  const quizId = params.get("quiz") || "";
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(true);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [step, setStep] = useState(0);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [done, setDone] = useState(false);
  const [output, setOutput] = useState("");
  const [running, setRunning] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [card, setCard] = useState<{ ok: boolean; seconds: number; output: string } | null>(null);
  const started = useRef(Date.now());

  useEffect(() => {
    if (!quizId) {
      setStatus("O quiz ainda não foi enviado.");
      setBusy(false);
      return;
    }
    let cancel = false;
    setBusy(true);
    fetch("/api/debug", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quizId }),
    })
      .then((response) => response.json())
      .then((payload) => {
        if (cancel) return;
        if (payload.error) {
          setStatus(payload.error);
          return;
        }
        setTasks(payload.tasks);
        setStep(0);
        setDrafts(Object.fromEntries(payload.tasks.map((task: Task) => [task.id, task.code])));
        setStatus("");
        started.current = Date.now();
      })
      .catch(() => {
        if (!cancel) setStatus("Não foi possível abrir o debug.");
      })
      .finally(() => {
        if (!cancel) setBusy(false);
      });
    return () => {
      cancel = true;
    };
  }, [quizId]);

  useEffect(() => {
    if (!quizId || !tasks.length) return;
    preloadLab(quizId).catch(() => undefined);
  }, [quizId, tasks.length]);

  useEffect(() => {
    started.current = Date.now();
    setCard(null);
    setOutput("");
  }, [step]);

  async function finish(nextDrafts: Record<string, string>) {
    setBusy(true);
    try {
      const response = await fetch("/api/debug/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          quizId,
          userId: userId(),
          fixes: tasks.map((item) => ({ id: item.id, code: nextDrafts[item.id] ?? "" })),
        }),
      });
      const payload = await response.json();
      if (!response.ok || payload.error) {
        setStatus(payload.error || "Não foi possível registrar.");
        return;
      }
      router.replace(`/prova/aviso?quiz=${quizId}`);
    } catch {
      setStatus("Não foi possível registrar.");
    } finally {
      setBusy(false);
    }
  }

  async function runAndJudge() {
    if (!task) return;
    setRunning(true);
    setStatus("");
    try {
      const response = await fetch("/api/debug/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ language: task.language, code: drafts[task.id] ?? "" }),
      });
      const payload = await response.json();
      const text = payload.output || payload.error || "(sem saída)";
      const ok = Boolean(payload.ok) && !payload.error;
      setOutput(text);
      setCard({ ok, seconds: Math.max(1, Math.round((Date.now() - started.current) / 1000)), output: text });
    } catch {
      const text = "Não foi possível rodar o código.";
      setOutput(text);
      setCard({ ok: false, seconds: Math.max(1, Math.round((Date.now() - started.current) / 1000)), output: text });
    } finally {
      setRunning(false);
    }
  }

  function goNext() {
    setCard(null);
    if (step >= tasks.length - 1) {
      finish(drafts);
      return;
    }
    setStep((current) => current + 1);
  }

  const task = tasks[step];
  const waiting = !task;

  if (!accepted || waiting) {
    return (
      <PhaseGate
        step="Próxima fase · Debug"
        kicker="Debug"
        title="Como vão ser os códigos."
        lead=""
        points={[
          "Cinco códigos, nas linguagens que você escolheu. Um por vez.",
          "O erro não é de sintaxe. O programa roda e o resultado mente.",
          "Em cima do editor está o contrato: o que a função faz, o que devolve e um exemplo.",
          "Compare a saída com o exemplo. O bug está na regra, no limite ou no caso vazio.",
          "Próximo roda o código. Só segue se ele terminar sem erro.",
          "Quando você segue, o código anterior fica para trás. Não dá para voltar nele.",
        ]}
        accepted={accepted}
        pending={waiting}
        error={waiting && !busy ? status : ""}
        loadingText="Os códigos estão sendo montados para a sua trilha."
        onAgree={() => setAccepted(true)}
      />
    );
  }

  return (
    <NoCopy as="main" className="flow">
      <div className="wrap">
        <p className="kicker">Debug {`${step + 1} de ${tasks.length}`}</p>
        <h1>Ache o erro.</h1>
        <p className="lead">Um código por vez. Próximo roda o arquivo. Só passa se ele terminar sem erro.</p>
        <p className="status">{status}</p>
        {task && !done && (
          <div className="debug-board">
            <aside className="debug-brief">
              <p className="exam-card-kicker">{task.filename}</p>
              <p className="debug-lang">{task.language}</p>
              <p>{task.ask}</p>
              {task.returns && (
                <>
                  <p className="exam-card-kicker">Deve devolver</p>
                  <p>{task.returns}</p>
                </>
              )}
              {task.signature && (
                <>
                  <p className="exam-card-kicker">Assinatura</p>
                  <p>{task.signature}</p>
                </>
              )}
              {task.example && (
                <>
                  <p className="exam-card-kicker">Exemplo</p>
                  <p>{task.example}</p>
                </>
              )}
              {(task.rules || []).length > 0 && (
                <ul>
                  {task.rules.map((rule) => (
                    <li key={rule}>{rule}</li>
                  ))}
                </ul>
              )}
            </aside>
            <section className="debug-stage">
              <textarea
                className="codepad copy-ok"
                value={drafts[task.id] ?? ""}
                spellCheck={false}
                onChange={(event) => setDrafts((current) => ({ ...current, [task.id]: event.target.value }))}
              />
              <div className="bench-terminal copy-ok">
                <p className="bench-terminal-label">Terminal</p>
                <pre>{output || "A saída aparece depois de Próximo."}</pre>
              </div>
              <div className="flow-actions">
                <button className="btn btn-primary" type="button" onClick={runAndJudge} disabled={busy || running}>
                  {running ? "Rodando..." : step >= tasks.length - 1 ? "Rodar e seguir" : "Próximo"} <span aria-hidden="true">→</span>
                </button>
              </div>
            </section>
          </div>
        )}
        {card && (
          <div className="debug-veil">
            <div className={card.ok ? "debug-result is-ok" : "debug-result is-bad"}>
              <p className="exam-card-kicker">{card.ok ? "Passou" : "Falhou"}</p>
              <h2>{card.ok ? `Parabéns. Você fez em ${card.seconds} segundos.` : "O código falhou."}</h2>
              <pre>{card.output}</pre>
              <div className="flow-actions">
                {card.ok ? (
                  <button className="btn btn-primary" type="button" onClick={goNext} disabled={busy}>
                    {step >= tasks.length - 1 ? "Seguir para o mini projeto" : "Próximo código"} <span aria-hidden="true">→</span>
                  </button>
                ) : (
                  <button className="btn btn-primary" type="button" onClick={() => setCard(null)}>
                    Voltar e corrigir
                  </button>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </NoCopy>
  );
}

export default function DebugPage() {
  return (
    <Suspense fallback={<main className="flow"><div className="wrap"><p>Abrindo o debug.</p></div></main>}>
      <DebugScreen />
    </Suspense>
  );
}
