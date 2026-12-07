"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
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
  const [status, setStatus] = useState("Montando o primeiro código.");
  const [busy, setBusy] = useState(false);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [step, setStep] = useState(0);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [done, setDone] = useState(false);
  const [output, setOutput] = useState("");
  const [running, setRunning] = useState(false);

  useEffect(() => {
    if (!quizId) {
      setStatus("O quiz ainda não foi enviado.");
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

  async function runCurrent() {
    if (!task) return;
    setRunning(true);
    setOutput("Rodando...");
    try {
      const response = await fetch("/api/debug/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ language: task.language, code: drafts[task.id] ?? "" }),
      });
      const payload = await response.json();
      setOutput(payload.output || payload.error || "(sem saída)");
    } catch {
      setOutput("Não foi possível rodar o código.");
    } finally {
      setRunning(false);
    }
  }

  function advance() {
    const last = step >= tasks.length - 1;
    if (last) {
      finish(drafts);
      return;
    }
    const next = step + 1;
    setStep(next);
    setOutput("");
    setStatus("");
  }

  const task = tasks[step];

  return (
    <main className="flow">
      <div className="wrap">
        <p className="kicker">Debug {tasks.length ? `${step + 1} de ${tasks.length}` : ""}</p>
        <h1>Ache o erro.</h1>
        <p className="lead">Um código por vez. Quando você segue, o anterior fica para trás.</p>
        <p className="status">{status}</p>

        {task && !done && (
          <div className="ide ide-single">
            <section>
              <div className="ide-bar">
                <span>{task.filename}</span>
                <span>{task.language}</span>
              </div>
              <dl className="ask">
                <div>
                  <dt>Tarefa</dt>
                  <dd>{task.ask}</dd>
                </div>
                {task.returns && (
                  <div>
                    <dt>Deve retornar</dt>
                    <dd>{task.returns}</dd>
                  </div>
                )}
                {task.signature && (
                  <div>
                    <dt>Assinatura</dt>
                    <dd>{task.signature}</dd>
                  </div>
                )}
                {task.example && (
                  <div>
                    <dt>Exemplo</dt>
                    <dd>{task.example}</dd>
                  </div>
                )}
                {(task.rules || []).length > 0 && (
                  <div>
                    <dt>Regras</dt>
                    <dd>{task.rules.join(" · ")}</dd>
                  </div>
                )}
              </dl>
              <textarea
                className="codepad"
                value={drafts[task.id] ?? ""}
                spellCheck={false}
                onChange={(event) => setDrafts((current) => ({ ...current, [task.id]: event.target.value }))}
              />
              <div className="terminal">
                <p>terminal</p>
                <pre>{output || task.symptom || "sem saída"}</pre>
              </div>
            </section>
          </div>
        )}

        {task && !done && (
          <div className="flow-actions">
            <button className="btn btn-ghost" type="button" onClick={runCurrent} disabled={busy || running}>
              Rodar
            </button>
            <button className="btn btn-primary" type="button" onClick={advance} disabled={busy || running}>
              {step >= tasks.length - 1 ? "Seguir para o mini projeto" : "Próximo"} <span aria-hidden="true">→</span>
            </button>
          </div>
        )}
      </div>
    </main>
  );
}

export default function DebugPage() {
  return (
    <Suspense fallback={<main className="flow"><div className="wrap"><p>Abrindo o debug.</p></div></main>}>
      <DebugScreen />
    </Suspense>
  );
}
