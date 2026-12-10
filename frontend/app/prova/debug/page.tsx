"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { AccountBar } from "@/components/account-bar";
import { NoCopy } from "@/components/no-copy";
import { PhaseGate } from "@/components/phase-gate";
import { WaitTicTacToe } from "@/components/wait-tictactoe";
import { loadDebug, preloadLab, progress, runDebug, saveDebug, saveDraft } from "@/lib/api";
import { accessToken, loginUrl } from "@/lib/auth";
import { examPath, loadExam, rememberExam, saveExam } from "@/lib/exam-session";

type Task = {
  id: string;
  topic?: string;
  language: string;
  filename: string;
  symptom: string;
  code: string;
  clientRequest?: string;
  context?: string;
  constraints?: string[];
  ask?: string;
  signature?: string;
  returns?: string;
  example?: string;
  expect?: string;
  rules?: string[];
};

const TRY_LIMIT = 3;

function formatRunMs(ms: number) {
  const value = Math.max(0, Math.round(ms));
  if (value < 1000) return `${value} ms`;
  const seconds = value / 1000;
  return `${seconds.toFixed(seconds < 10 ? 1 : 0).replace(".", ",")} s`;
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
  const [card, setCard] = useState<{ ok: boolean; ms: number; output: string; exhausted?: boolean; passedTests?: number; totalTests?: number } | null>(null);
  const [tries, setTries] = useState<Record<string, number>>({});
  const [skipped, setSkipped] = useState<string[]>([]);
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
    setBusy(true);
    setStatus("");
    (async () => {
      const state = await progress(quizId).catch(() => null);
      if (cancel) return;
      if (!state) {
        setStatus("Não foi possível abrir o debug.");
        setBusy(false);
        return;
      }
      if (state.error) {
        setStatus(state.error);
        setBusy(false);
        return;
      }
      if (state.token) rememberExam(quizId, state.token, state.area);
      if (state.phase && state.phase !== "debug" && state.phase !== "quiz") {
        router.replace(examPath(state.phase, quizId, state.area));
        return;
      }
      const savedDrafts = state.debugDrafts || {};
      const savedStep = state.debugStep || 0;
      const savedTries = state.debugTries && typeof state.debugTries === "object" ? state.debugTries : {};
      setTries(savedTries);
      setSkipped(Array.isArray(state.debugSkipped) ? state.debugSkipped.map(String) : []);
      try {
        const payload = await loadDebug(quizId);
        if (cancel) return;
        if (payload?.error) {
          setStatus(payload.error);
          setBusy(false);
          return;
        }
        if (Array.isArray(payload.tasks) && payload.tasks.length > 0) {
          setTasks(payload.tasks);
          const initial = Object.fromEntries(payload.tasks.map((task: Task) => [task.id, task.code]));
          setDrafts({ ...initial, ...savedDrafts });
          setStep(Math.min(savedStep, payload.tasks.length - 1));
          setStatus("");
          started.current = Date.now();
          setBusy(false);
          return;
        }
        setStatus("O serviço não devolveu os desafios de debug.");
      } catch {
        if (!cancel) setStatus("Não foi possível abrir o debug. Tente novamente.");
      }
      if (!cancel) {
        setBusy(false);
      }
    })();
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
    setOutput("");
    setLastOk(false);
    setPassedCode("");
    const current = tasks[step];
    if (current && skipped.includes(current.id)) {
      setCard({
        ok: false,
        exhausted: true,
        ms: 0,
        output: "Você atingiu o limite de tentativas nesse código",
      });
      return;
    }
    setCard(null);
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

  function rememberTries(payload: { tries?: number; skipped?: string[]; taskId?: string }) {
    if (task && payload.tries != null) {
      setTries((current) => ({ ...current, [task.id]: Number(payload.tries) }));
    }
    if (Array.isArray(payload.skipped)) setSkipped(payload.skipped.map(String));
  }

  async function runFile() {
    if (!task || running || busy) return false;
    if (skipped.includes(task.id) || (tries[task.id] || 0) >= TRY_LIMIT) {
      setCard({ ok: false, exhausted: true, ms: 0, output: output || "Você atingiu o limite de tentativas nesse código" });
      return false;
    }
    setRunning(true);
    setStatus("");
    setLastOk(false);
    const began = Date.now();
    try {
      const payload = await runDebug({
        quizId,
        taskId: task.id,
        language: task.language,
        code: drafts[task.id] ?? "",
      });
      const exhausted = Boolean(payload.exhausted);
      const text = payload.output || payload.error || payload.limit || "(sem saída)";
      const ok = Boolean(payload.ok) && !payload.error && !exhausted;
      const ms = Number(payload.ms);
      rememberTries(payload);
      setOutput(text);
      setLastOk(ok);
      setPassedCode(ok ? (drafts[task.id] ?? "") : "");
      setCard({
        ok,
        exhausted,
        ms: Number.isFinite(ms) ? ms : Date.now() - began,
        output: text,
        passedTests: Number(payload.passedTests || 0),
        totalTests: Number(payload.totalTests || 3),
      });
      if (!ok && !exhausted) {
        const left = payload.triesLeft != null ? Number(payload.triesLeft) : Math.max(0, TRY_LIMIT - Number(payload.tries || 0));
        setStatus(left === 1 ? "Última tentativa neste código." : `Os testes ocultos ainda falham. Restam ${left} tentativas.`);
      }
      return ok;
    } catch {
      const text = "Não foi possível rodar o código.";
      setOutput(text);
      setLastOk(false);
      setPassedCode("");
      setCard({ ok: false, ms: Date.now() - began, output: text });
      return false;
    } finally {
      setRunning(false);
    }
  }

  function goNext() {
    const skippedNow = Boolean(card?.exhausted) || Boolean(task && skipped.includes(task.id));
    if (!skippedNow && task && (drafts[task.id] ?? "") !== passedCode) {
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
  const used = task ? tries[task.id] || 0 : 0;
  const taskSkipped = Boolean(task && (skipped.includes(task.id) || card?.exhausted));
  const triesLeft = Math.max(0, TRY_LIMIT - used);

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
          "À esquerda está o problema, na linguagem que você escolheu. À direita, o código e o aviso das 3 execuções.",
          "Três testes ocultos chamam a função. Print da resposta não passa.",
          "A função precisa da lógica. Retorno fixo ou copiar o exemplo não basta.",
          "Cada código tem três tentativas. Se não passar, segue para o próximo.",
          "Quando você segue, o código anterior fica para trás. Não dá para voltar nele.",
        ]}
        accepted={accepted}
        pending={waiting}
        error={waiting && !busy ? status : ""}
        loadingText="Gerando seus códigos. Espere um pouco."
        onAgree={() => setAccepted(true)}
      >
        <WaitTicTacToe />
      </PhaseGate>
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
        {status ? <p className="status">{status}</p> : null}
        {task && !done && (
          <div className="debug-board">
            <aside className="debug-brief">
              <p className="debug-file">{task.topic ? `${task.topic} · ` : ""}{task.language} · {step + 1} / {tasks.length}</p>
              <h2>{task.filename.replace(/\.[^.]+$/, "").replaceAll("_", " ")}</h2>
              {task.clientRequest ? (
                <section className="debug-customer" aria-label="Pedido do cliente">
                  <p className="debug-customer-label">Pedido do cliente</p>
                  <p>{task.clientRequest}</p>
                </section>
              ) : null}
              {task.context ? (
                <section className="debug-customer-context">
                  <p className="debug-customer-label">Contexto do sistema</p>
                  <p>{task.context}</p>
                </section>
              ) : null}
              <p className="debug-ask">{task.ask}</p>
              {task.returns ? <p className="debug-returns">{task.returns}</p> : null}
              {task.signature ? <pre className="debug-sig">{task.signature}</pre> : null}
              {task.example ? (
                <div className="debug-example">
                  <p>Exemplo</p>
                  <label>
                    Entrada
                    <code>{task.example.split(/→|->/)[0]?.trim()}</code>
                  </label>
                  <label>
                    Saída
                    <code>{task.example.split(/→|->/).slice(1).join("→").trim() || task.example}</code>
                  </label>
                </div>
              ) : null}
              {(task.rules || []).length > 0 && (
                <ul className="debug-rules">
                  {(task.rules ?? []).map((rule) => (
                    <li key={rule}>{rule}</li>
                  ))}
                </ul>
              )}
              {(task.constraints || []).length > 0 && (
                <div className="debug-constraints">
                  <p>Restrições do cenário</p>
                  <ul>
                    {task.constraints?.map((constraint, index) => <li key={`${index}-${constraint}`}>{constraint}</li>)}
                  </ul>
                </div>
              )}
              <p className="debug-note">3 testes ocultos chamam a função. Print da resposta não passa.</p>
            </aside>
            <section className="debug-stage">
              <div className="debug-ide">
                <div className="ide-bar">
                  <span>{task.filename}</span>
                  <b>{task.language}</b>
                </div>
                <div className="debug-editor">
                  <pre className="debug-gutter" aria-hidden="true">
                    {(drafts[task.id] ?? " ").split("\n").map((_, index) => String(index + 1)).join("\n")}
                  </pre>
                  <textarea
                    className="codepad copy-ok"
                    value={drafts[task.id] ?? ""}
                    spellCheck={false}
                    onScroll={(event) => {
                      const gutter = event.currentTarget.previousElementSibling;
                      if (gutter) gutter.scrollTop = event.currentTarget.scrollTop;
                    }}
                    onChange={(event) => {
                      setLastOk(false);
                      setPassedCode("");
                      setDrafts((current) => ({ ...current, [task.id]: event.target.value }));
                    }}
                    onKeyDown={(event) => {
                      if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
                        event.preventDefault();
                        if (!taskSkipped) void runFile();
                      }
                    }}
                  />
                </div>
                <p className="debug-warning" role="status">
                  {taskSkipped || triesLeft === 0
                    ? "WARNING: Você só tem direito a 3 runs do terminal. Faltam 0."
                    : `WARNING: Você só tem direito a 3 runs do terminal, use direito. Faltam ${triesLeft}.`}
                </p>
                <div className="debug-runbar">
                  <span>{task.language}</span>
                  <button type="button" disabled={busy || running || taskSkipped} onClick={() => void runFile()}>
                    {running ? "..." : "Rodar"}
                  </button>
                  {(lastOk || taskSkipped) && (
                    <button type="button" className="is-next" disabled={busy || running} onClick={goNext}>
                      {step >= tasks.length - 1 ? "Seguir para o mini projeto" : "Próximo"}
                    </button>
                  )}
                </div>
                <div className="debug-term copy-ok">
                  <p>Testes</p>
                  <pre>{output || "Aperte Rodar. Cada execução gasta uma das 3 runs."}</pre>
                </div>
              </div>
            </section>
          </div>
        )}
        {card && (
          <div
            className="debug-veil"
            onClick={() => {
              if (!card.ok && !card.exhausted) setCard(null);
            }}
          >
            <div
              className={`debug-result ${card.ok ? "is-ok" : card.exhausted ? "is-limit" : "is-bad"}`}
              onClick={(event) => event.stopPropagation()}
            >
              <p className="exam-card-kicker">{card.ok ? "Passou" : card.exhausted ? "Limite" : "Deu erro"}</p>
              <h2>
                {card.ok
                  ? "Os 3 testes passaram."
                  : card.exhausted
                    ? "Você atingiu o limite de tentativas nesse código"
                    : "Os testes ocultos não passaram."}
              </h2>
              <p className="debug-result-time">
                {card.ok ? "3/3" : `${card.passedTests ?? 0}/${card.totalTests ?? 3}`} testes
                {card.ms ? ` · ${formatRunMs(card.ms)}` : ""}
              </p>
              {card.output ? <pre>{card.output}</pre> : null}
              <div className="flow-actions">
                {card.ok || card.exhausted ? (
                  <button className="btn btn-primary" type="button" onClick={goNext} disabled={busy}>
                    {step >= tasks.length - 1 ? "Seguir para o mini projeto" : "Próximo código"} <span aria-hidden="true">→</span>
                  </button>
                ) : (
                  <button className="btn btn-primary" type="button" onClick={() => setCard(null)}>
                    Corrigir de novo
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
