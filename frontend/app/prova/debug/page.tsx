"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { AccountBar } from "@/components/account-bar";
import { NoCopy } from "@/components/no-copy";
import { PhaseGate } from "@/components/phase-gate";
import { loadDebug, preloadLab, progress, runDebug, saveDebug, saveDraft } from "@/lib/api";
import { accessToken, loginUrl } from "@/lib/auth";
import { examPath, loadExam, rememberExam, saveExam } from "@/lib/exam-session";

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
  expect?: string;
  rules?: string[];
};

function runHint(task: Task): string {
  const name = task.filename || "main.py";
  const lang = (task.language || "").toLowerCase();
  if (lang === "python" || lang === "py") return `python ${name}`;
  if (lang === "javascript" || lang === "js") return `node ${name}`;
  if (lang === "typescript" || lang === "ts") return `node ${name}`;
  if (lang === "java") return `java ${name.replace(/\.java$/i, "")}`;
  if (lang === "go") return `go run ${name}`;
  if (lang === "c#" || lang === "csharp") return "dotnet run";
  if (lang === "rust") return `rustc ${name}`;
  if (lang === "sql") return `sqlite3 ${name}`;
  return name;
}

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
  const [lastOk, setLastOk] = useState(false);
  const [passedCode, setPassedCode] = useState("");
  const [accepted, setAccepted] = useState(false);
  const [card, setCard] = useState<{ ok: boolean; seconds: number; output: string } | null>(null);
  const started = useRef(Date.now());

  useEffect(() => {
    if (!accessToken()) {
      window.location.href = loginUrl(`/prova/debug?quiz=${quizId}`);
      return;
    }
    if (!quizId) {
      setStatus("O quiz ainda não foi enviado.");
      setBusy(false);
      return;
    }
    const stored = loadExam();
    if (stored && stored.quizId !== quizId) {
      saveExam({ ...stored, quizId });
    }
    let cancel = false;
    let savedDrafts: Record<string, string> = {};
    let savedStep = 0;
    setBusy(true);
    progress(quizId)
      .then((state) => {
        if (cancel) return null;
        if (state?.error) {
          setStatus(state.error);
          return null;
        }
        if (state?.token) rememberExam(quizId, state.token, state.area);
        if (state?.phase && state.phase !== "debug" && state.phase !== "quiz") {
          router.replace(examPath(state.phase, quizId, state.area));
          return null;
        }
        savedDrafts = state?.debugDrafts || {};
        savedStep = state?.debugStep || 0;
        return loadDebug(quizId);
      })
      .then((payload) => {
        if (cancel || !payload) return;
        if (payload.error) {
          setStatus(payload.error);
          return;
        }
        setTasks(payload.tasks);
        const initial = Object.fromEntries(payload.tasks.map((task: Task) => [task.id, task.code]));
        setDrafts({ ...initial, ...savedDrafts });
        const nextStep = Math.min(savedStep, Math.max(0, payload.tasks.length - 1));
        setStep(nextStep);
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
    setLastOk(false);
    setPassedCode("");
  }, [step]);

  useEffect(() => {
    if (!quizId || !tasks.length) return;
    const timer = window.setTimeout(() => {
      void saveDraft("debug", { drafts, step });
    }, 400);
    return () => window.clearTimeout(timer);
  }, [drafts, quizId, step, tasks.length]);

  async function finish(nextDrafts: Record<string, string>) {
    setBusy(true);
    try {
      const payload = await saveDebug({
        quizId,
        fixes: tasks.map((item) => ({ id: item.id, code: nextDrafts[item.id] ?? "" })),
      });
      if (payload.error) {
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

  async function runFile() {
    if (!task || running || busy) return false;
    setRunning(true);
    setStatus("");
    setLastOk(false);
    try {
      const payload = await runDebug({
        quizId,
        taskId: task.id,
        language: task.language,
        code: drafts[task.id] ?? "",
      });
      const text = payload.output || payload.error || "(sem saída)";
      const ok = Boolean(payload.ok) && !payload.error;
      setOutput(text);
      setLastOk(ok);
      setPassedCode(ok ? (drafts[task.id] ?? "") : "");
      if (ok) {
        setCard({ ok: true, seconds: Math.max(1, Math.round((Date.now() - started.current) / 1000)), output: text });
      }
      return ok;
    } catch {
      setOutput("Não foi possível rodar o código.");
      setLastOk(false);
      setPassedCode("");
      return false;
    } finally {
      setRunning(false);
    }
  }

  async function submitOrNext() {
    if (lastOk) {
      goNext();
      return;
    }
    const ok = await runFile();
    if (!ok) setStatus("A saída ainda não bate com o exemplo. Corrija e rode de novo.");
  }

  function goNext() {
    if (task && (drafts[task.id] ?? "") !== passedCode) {
      setCard(null);
      setLastOk(false);
      setPassedCode("");
      setStatus("Rode de novo. O código mudou depois de passar.");
      return;
    }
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
          "Rodar executa o arquivo no terminal. Compare a saída com o exemplo.",
          "Próximo só segue se a saída bater com o exemplo do contrato.",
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
    <NoCopy as="main" className="flow exam debug-page">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <a className="logo" href="/home">
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>
          <div className="exam-bar-meta">
            <p>Passo 3 de 4 · Debug {`${step + 1} de ${tasks.length}`}</p>
            <AccountBar compact />
          </div>
        </div>
      </header>
      <div className="wrap debug-wrap">
        <p className="kicker">Debug {`${step + 1} de ${tasks.length}`}</p>
        <h1>Ache o erro.</h1>
        <p className="lead">Um código por vez. Rodar executa no terminal. Só passa se a saída bater com o exemplo.</p>
        {status ? <p className="status">{status}</p> : null}
        {task && !done && (
          <div className="debug-board">
            <aside className="debug-brief">
              <p className="debug-file">{task.filename}</p>
              <p className="debug-lang">{task.language}</p>
              <p className="debug-ask">{task.ask}</p>
              <dl className="debug-spec">
                {task.returns && (
                  <div>
                    <dt>Deve devolver</dt>
                    <dd>{task.returns}</dd>
                  </div>
                )}
                {task.signature && (
                  <div>
                    <dt>Assinatura</dt>
                    <dd className="debug-sig">{task.signature}</dd>
                  </div>
                )}
                {task.example && (
                  <div>
                    <dt>Exemplo</dt>
                    <dd>{task.example}</dd>
                  </div>
                )}
                {task.expect && (
                  <div>
                    <dt>Saída esperada</dt>
                    <dd className="debug-expect">{task.expect}</dd>
                  </div>
                )}
              </dl>
              {(task.rules || []).length > 0 && (
                <ul className="debug-rules">
                  {task.rules.map((rule) => (
                    <li key={rule}>{rule}</li>
                  ))}
                </ul>
              )}
            </aside>
            <section className="debug-stage">
              <div className="debug-ide">
                <div className="ide-bar">
                  <span>{task.filename}</span>
                  <span>{task.language}</span>
                </div>
                <textarea
                  className="codepad copy-ok"
                  value={drafts[task.id] ?? ""}
                  spellCheck={false}
                  onChange={(event) => {
                    setLastOk(false);
                    setPassedCode("");
                    setDrafts((current) => ({ ...current, [task.id]: event.target.value }));
                  }}
                  onKeyDown={(event) => {
                    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
                      event.preventDefault();
                      void runFile();
                    }
                  }}
                />
                <div className="debug-term copy-ok">
                  <p>Terminal</p>
                  <pre>{output || "Aperte Rodar para executar o arquivo. A saída aparece aqui."}</pre>
                  <form
                    className="terminal-line"
                    onSubmit={(event) => {
                      event.preventDefault();
                      void runFile();
                    }}
                  >
                    <span>$ {runHint(task)}</span>
                    <button type="submit" disabled={busy || running}>
                      {running ? "..." : "Rodar"}
                    </button>
                  </form>
                </div>
              </div>
              <div className="flow-actions">
                <button className="btn btn-primary" type="button" onClick={() => void submitOrNext()} disabled={busy || running}>
                  {running ? "Rodando..." : lastOk ? (step >= tasks.length - 1 ? "Seguir para o mini projeto" : "Próximo") : "Rodar e seguir"} <span aria-hidden="true">→</span>
                </button>
              </div>
            </section>
          </div>
        )}
        {card?.ok && (
          <div className="debug-veil">
            <div className="debug-result is-ok">
              <p className="exam-card-kicker">Passou</p>
              <h2>{`Parabéns. Você fez em ${card.seconds} segundos.`}</h2>
              <pre>{card.output}</pre>
              <div className="flow-actions">
                <button className="btn btn-primary" type="button" onClick={goNext} disabled={busy}>
                  {step >= tasks.length - 1 ? "Seguir para o mini projeto" : "Próximo código"} <span aria-hidden="true">→</span>
                </button>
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
