"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { AccountBar } from "@/components/account-bar";
import { NoCopy } from "@/components/no-copy";
import { PhaseGate } from "@/components/phase-gate";
import { enterExamPhase, fetchGenerationStatus, loadDebug, preloadLab, progress, runDebug, saveDebug, saveDraft } from "@/lib/api";
import { accessToken, loginUrl } from "@/lib/auth";
import { handleCodeTabKey } from "@/lib/code-indent";
import { examPath, loadExam, rememberExam, saveExam } from "@/lib/exam-session";

type Task = {
  id: string;
  topic?: string;
  language: string;
  filename: string;
  code: string;
  client?: { pedido_do_cliente?: string; contexto_do_sistema?: string };
  examples?: { input: string; output: string; reasoning: string }[];
  edge_cases?: { situacao: string; input: string; output: string }[];
};

const TRY_LIMIT = 3;
const DEBUG_LOAD_MAX_WAIT_MS = 12 * 60 * 1000;
const DEBUG_LOAD_DELAY_MS = 2500;

function sleep(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

function debugLoadRetryable(error: string) {
  return /indisponível|tente novamente|não foi possível|serviço de ia|generating|preparando/i.test(error);
}

async function debugGenerationNote(
  quizId: string,
  onNote: (text: string) => void,
): Promise<"failed" | "pending"> {
  const gen = await fetchGenerationStatus(quizId).catch(() => null);
  if (gen?.generation?.debug === "failed") return "failed";
  const slots = gen?.generation?.items?.debug;
  if (Array.isArray(slots) && slots.length > 0) {
    const pending = slots.filter((row) => !row.ready);
    if (pending.length === 0) {
      onNote("Desafios prontos; carregando do cache…");
      return "pending";
    }
    const labels = pending.map((row) => String(row.slot + 1)).join(" e ");
    onNote(`Preparando desafio${pending.length > 1 ? "s" : ""} ${labels}…`);
    return "pending";
  }
  onNote("Aguardando a geração do debug…");
  return "pending";
}

async function loadDebugWithRetry(
  quizId: string,
  onRetry: (attempt: number, note?: string) => void,
) {
  const started = Date.now();
  let attempt = 0;
  let lastError = "";
  while (Date.now() - started < DEBUG_LOAD_MAX_WAIT_MS) {
    const elapsedSeconds = Math.floor((Date.now() - started) / 1000);
    onRetry(attempt);
    try {
      const payload = await loadDebug(quizId);
      if (Array.isArray(payload?.tasks) && payload.tasks.length > 0) return payload;
      if (payload?.status === "generating") {
        lastError = "";
      } else {
        const message = typeof payload?.error === "string" ? payload.error : "";
        if (message && !debugLoadRetryable(message)) return payload;
        lastError = message;
      }
    } catch (error) {
      lastError = error instanceof Error ? error.message : "Falha temporária de conexão";
    }

    const generationState = await debugGenerationNote(quizId, (text) => onRetry(attempt, text));
    if (generationState === "failed") {
      return { error: "A geração do debug falhou. Tente novamente para iniciar outra tentativa." };
    }
    onRetry(attempt, `Preparando o debug… ${elapsedSeconds}s`);
    attempt += 1;
    await sleep(DEBUG_LOAD_DELAY_MS);
  }
  return {
    error: lastError
      ? `O debug não ficou pronto após alguns minutos. Último erro: ${lastError}`
      : "O debug ainda está sendo gerado após alguns minutos. Tente novamente em instantes.",
  };
}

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
  const [generatingNote, setGeneratingNote] = useState("");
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
      void enterExamPhase("debug", quizId).catch(() => undefined);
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
        setGeneratingNote("Preparando o debug…");
        const payload = await loadDebugWithRetry(quizId, (_attempt, note) => {
          if (!cancel) {
            setGeneratingNote(note || "Preparando o debug…");
          }
        });
        if (cancel) return;
        setGeneratingNote("");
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
          "Dois códigos, nas linguagens que você escolheu. Um por vez.",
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
        loadingText={generatingNote || "Gerando seus códigos. Espere um pouco."}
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
        {status ? <p className="status">{status}</p> : null}
        {task && !done && (
          <div className="debug-board">
            <aside className="debug-brief">
              <p className="debug-file">{task.topic ? `${task.topic} · ` : ""}{task.language} · {step + 1} / {tasks.length}</p>
              <h2>Desafio de depuração</h2>
              {task.client?.pedido_do_cliente ? (
                <section className="debug-customer" aria-label="Pedido do cliente">
                  <p className="debug-customer-label">Pedido do cliente</p>
                  <p>{task.client.pedido_do_cliente}</p>
                </section>
              ) : null}
              {task.client?.contexto_do_sistema ? (
                <section className="debug-customer-context">
                  <p className="debug-customer-label">Contexto do sistema</p>
                  <p>{task.client.contexto_do_sistema}</p>
                </section>
              ) : null}
              {!!task.examples?.length && (
                <section className="debug-case-list" aria-label="Exemplos">
                  <p className="debug-customer-label">Exemplos</p>
                  {task.examples.map((example, index) => (
                    <article className="debug-case" key={`${index}-${example.input}`}>
                      <p><strong>Entrada:</strong> <code>{example.input}</code></p>
                      <p><strong>Resultado esperado:</strong> <code>{example.output}</code></p>
                      <p>{example.reasoning}</p>
                    </article>
                  ))}
                </section>
              )}
              {!!task.edge_cases?.length && (
                <section className="debug-case-list" aria-label="Casos de borda">
                  <p className="debug-customer-label">Casos de borda</p>
                  {task.edge_cases.map((edge, index) => (
                    <article className="debug-case" key={`${index}-${edge.situacao}`}>
                      <p><strong>{edge.situacao}</strong></p>
                      <p><strong>Entrada:</strong> <code>{edge.input}</code></p>
                      <p><strong>Resultado esperado:</strong> <code>{edge.output}</code></p>
                    </article>
                  ))}
                </section>
              )}
              <p className="debug-note">3 testes ocultos chamam a função. Print da resposta não passa.</p>
            </aside>
            <section className="debug-stage">
              <div className="debug-ide">
                <div className="ide-bar">
                  <span>Código do desafio</span>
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
                      if (
                        handleCodeTabKey(event, {
                          value: drafts[task.id] ?? "",
                          hint: task.filename || task.language,
                          onChange: (nextValue) => {
                            setLastOk(false);
                            setPassedCode("");
                            setDrafts((current) => ({ ...current, [task.id]: nextValue }));
                          },
                        })
                      ) {
                        return;
                      }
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
