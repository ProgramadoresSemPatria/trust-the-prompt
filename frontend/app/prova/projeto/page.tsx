"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { NoCopy } from "@/components/no-copy";
import { PhaseGate } from "@/components/phase-gate";
import { chatProject, fetchGenerationStatus, loadProject, progress, saveDefense, saveDraft, saveProject } from "@/lib/api";
import { accessToken, loginUrl } from "@/lib/auth";
import { handleCodeTabKey } from "@/lib/code-indent";
import { examPath, rememberExam } from "@/lib/exam-session";

const WAITING = ["Pensando...", "Raciocinando...", "Projetando...", "Escrevendo os arquivos...", "Revisando a sugestão..."];
const DEFENSE_COUNT = 6;

type Source = { name: string; code: string };
type Line = { role: string; text: string };
type Piece = { name: string; job?: string; file?: string; function?: string; variables?: string[]; must?: string };
type ClientBrief = { sistema?: string; o_que_o_cliente_quer?: string; desafio?: string; uso_no_mundo_real?: string };
type Example = { input: string; output: string; reasoning: string };
type DefenseQuestion = { id: string; ask: string; kind?: string; cite?: string; context?: string; prompt?: string; marked?: string; snippet?: string; file?: string; options?: { id: string; text: string }[] };
type DefenseLoadPayload = {
  error?: string;
  defense?: DefenseQuestion[];
  status?: string;
  defensePicks?: { id: string; text?: string; option?: string }[];
};

type Project = {
  title: string;
  scenario?: string;
  brief: string;
  language?: string;
  client?: ClientBrief;
  examples?: Example[];
  pieces?: Piece[];
  acceptance: string[];
  label?: string;
  languages?: string[];
  chat?: Line[];
  phase?: "objective" | "change_plan";
  phaseRunsUsed?: number;
  phaseRunsRemaining?: number;
  phaseRunsLimit?: number;
  phaseNoticeDismissed?: boolean;
  showPhaseNotice?: boolean;
  changeAcceptance?: string[];
  changeCompleted?: boolean;
  changeExhausted?: boolean;
};

function emptyLabFile(language?: string): Source {
  const normalized = (language || "Python").trim().toLowerCase();
  const extension = normalized === "javascript" ? "js"
    : normalized === "typescript" ? "ts"
      : normalized === "java" ? "java"
        : normalized === "go" ? "go"
          : normalized === "c#" ? "cs"
            : normalized === "rust" ? "rs"
              : normalized === "sql" ? "sql" : "py";
  return { name: `main.${extension}`, code: "" };
}

function ProjectScreen() {
  const router = useRouter();
  const params = useSearchParams();
  const quizId = params.get("quiz") || "";
  const [status, setStatus] = useState("Abrindo o laboratório.");
  const [change, setChange] = useState("");
  const [phaseNoticeOpen, setPhaseNoticeOpen] = useState(false);
  const [defense, setDefense] = useState<DefenseQuestion[]>([]);
  const defenseSlots = useRef<Record<number, DefenseQuestion>>({});
  const pendingDefenseStep = useRef<number | null>(null);
  const defensePrefetch = useRef<Promise<DefenseLoadPayload | null> | null>(null);
  const [defenseStep, setDefenseStep] = useState(0);
  const [defenseGate, setDefenseGate] = useState(false);
  const [defenseAccepted, setDefenseAccepted] = useState(false);
  const [defenseError, setDefenseError] = useState("");
  const [defenseProgress, setDefenseProgress] = useState("");
  const defenseLoad = useRef<Promise<void> | null>(null);
  const [picks, setPicks] = useState<Record<string, string>>({});
  const [tokens, setTokens] = useState(0);
  const [tokenLimit, setTokenLimit] = useState(7000);
  const [busy, setBusy] = useState(false);
  const [project, setProject] = useState<Project | null>(null);
  const [briefTab, setBriefTab] = useState<"statement" | "examples" | "files-ai">("statement");
  const [hasUnreadAssistantMessage, setHasUnreadAssistantMessage] = useState(false);
  const lastAssistantMessageRef = useRef<string | null>(null);
  const [files, setFiles] = useState<Source[]>([]);
  const [open, setOpen] = useState(0);
  const [chat, setChat] = useState<Line[]>([]);
  const [draft, setDraft] = useState("");
  const [asking, setAsking] = useState(false);
  const [waitIndex, setWaitIndex] = useState(0);
  const [editing, setEditing] = useState<number | null>(null);
  const [rename, setRename] = useState("");
  const [command, setCommand] = useState("");
  const [log, setLog] = useState<string[]>([]);
  const [running, setRunning] = useState(false);

  const LAB_LOAD_ATTEMPTS = 5;
  const LAB_LOAD_DELAY_MS = 3000;
  const DEFENSE_LOAD_ATTEMPTS = 900;
  const DEFENSE_LOAD_DELAY_MS = 1000;

  function addDefenseQuestion(slot: number, question: DefenseQuestion) {
    if (slot < 0 || slot >= DEFENSE_COUNT) return;
    // Defense questions are always open-ended. Streamed item content carries
    // the internal rubric kind (e.g. "decisao"), while the regular project
    // payload already maps it to the UI kind "text". Normalize both paths.
    defenseSlots.current[slot] = { ...question, kind: "text", options: [] };
    const contiguous: DefenseQuestion[] = [];
    for (let index = 0; index < DEFENSE_COUNT; index += 1) {
      const item = defenseSlots.current[index];
      if (!item) break;
      contiguous.push(item);
    }
    setDefense(contiguous);
  }

  function allDefenseQuestionsReady() {
    return Array.from({ length: DEFENSE_COUNT }, (_, index) => Boolean(defenseSlots.current[index])).every(Boolean);
  }

  function prefetchDefense() {
    if (!defensePrefetch.current) {
      defensePrefetch.current = saveProject({ quizId, files, final: true }).catch(() => null);
    }
    return defensePrefetch.current;
  }

  useEffect(() => {
    const target = pendingDefenseStep.current;
    if (target !== null && target < defense.length) {
      pendingDefenseStep.current = null;
      setDefenseStep(target);
      setStatus("");
    }
  }, [defense]);

  async function loadLabWithRetry(id: string) {
    let last: { error?: string; status?: string; brief?: string } = { error: "Não foi possível abrir o laboratório." };
    for (let attempt = 0; attempt < LAB_LOAD_ATTEMPTS; attempt += 1) {
      const payload = await loadProject(id);
      if (payload?.brief || payload?.title) {
        return payload;
      }
      if (payload?.status === "generating") {
        last = payload;
        if (attempt < LAB_LOAD_ATTEMPTS - 1) {
          setStatus("Preparando o laboratório…");
          await new Promise((resolve) => window.setTimeout(resolve, LAB_LOAD_DELAY_MS));
          continue;
        }
        return { error: "O laboratório ainda está sendo montado. Tente novamente." };
      }
      last = payload || last;
      if (payload?.error) {
        return payload;
      }
    }
    return last;
  }

  useEffect(() => {
    if (!asking) return;
    const timer = window.setInterval(() => setWaitIndex((current) => (current + 1) % WAITING.length), 1400);
    return () => window.clearInterval(timer);
  }, [asking]);

  useEffect(() => {
    if (!accessToken()) {
      window.location.href = loginUrl(`/prova/projeto?quiz=${quizId}`);
      return;
    }
    if (!quizId) {
      setStatus("O debug ainda não foi enviado.");
      return;
    }
    let cancel = false;
    progress(quizId).then((state) => {
        if (cancel) return null;
        if (state?.token) rememberExam(quizId, state.token, state.area);
        if (state?.phase && state.phase !== "lab" && state.phase !== "defense") {
          router.replace(examPath(state.phase, quizId, state.area));
          return null;
        }
        return loadLabWithRetry(quizId);
      }).then((payload) => {
        if (cancel || !payload) return;
        if (payload.error) {
          setStatus(payload.error);
          return;
        }
        setProject(payload);
        setChat(payload.chat || []);
        setChange(payload.change || "");
        setPhaseNoticeOpen(Boolean(payload.showPhaseNotice));
        setTokens(payload.tokens || 0);
        setTokenLimit(payload.tokenLimit || 7000);
        if (Array.isArray(payload.files) && payload.files.length) {
          setFiles(payload.files);
          setOpen(0);
          setRename(payload.files[0]?.name || "");
        } else {
          setFiles([emptyLabFile(payload.language || payload.languages?.[0])]);
          setOpen(0);
        }
        setStatus("");
      })
      .catch(() => {
        if (!cancel) setStatus("Não foi possível abrir o laboratório.");
      });
    return () => {
      cancel = true;
    };
  }, [quizId]);

  useEffect(() => {
    if (!quizId || !files.length) return;
    const timer = window.setTimeout(() => {
      void saveDraft("lab", { files });
    }, 800);
    return () => window.clearTimeout(timer);
  }, [files, quizId]);

  useEffect(() => {
    const assistantMessages = chat.filter((line) => line.role === "assistant");
    const latestMessage = assistantMessages[assistantMessages.length - 1];
    if (!latestMessage) return;

    const signature = `${assistantMessages.length}:${latestMessage.text}`;
    if (lastAssistantMessageRef.current === null) {
      lastAssistantMessageRef.current = signature;
      return;
    }
    if (lastAssistantMessageRef.current !== signature) {
      lastAssistantMessageRef.current = signature;
      if (briefTab !== "files-ai") setHasUnreadAssistantMessage(true);
    }
  }, [briefTab, chat]);

  async function ask() {
    const message = draft.trim();
    if (!message || asking || tokens >= tokenLimit) return;
    setAsking(true);
    setWaitIndex(0);
    setDraft("");
    setChat((current) => [...current, { role: "user", text: message }]);
    try {
      const payload = await chatProject({ quizId, message, files });
      if (typeof payload.tokens === "number") setTokens(payload.tokens);
      if (payload.error) {
        const notice = payload.error || "A IA não respondeu.";
        setStatus(notice);
        if (String(notice).toLowerCase().includes("limite atingido")) {
          setChat((current) => [...current, { role: "assistant", text: notice }]);
        }
        return;
      }
      setChat(payload.chat || []);
      if (Array.isArray(payload.files) && (payload.changed || payload.files.length)) {
        setFiles(payload.files);
        const focus = Math.max(0, payload.files.length - 1);
        setOpen(focus);
        setRename(payload.files[focus]?.name || "");
      }
      setStatus("");
    } catch {
      setStatus("A IA não respondeu.");
    } finally {
      setAsking(false);
    }
  }

  function commitRename(index: number) {
    const name = rename.trim();
    setEditing(null);
    if (!name || /[\\/]/.test(name) || files.some((file, item) => item !== index && file.name === name)) {
      setStatus(name ? "Esse nome não serve ou já existe." : "");
      return;
    }
    setStatus("");
    setFiles((current) => current.map((file, item) => (item === index ? { ...file, name } : file)));
  }

  async function runTests() {
    if (running || busy) return;
    setRunning(true);
    setStatus("");
    try {
      const payload = await saveProject({ quizId, files, final: false });
      if (payload.error) {
        setStatus(payload.error);
        return;
      }
      const limit = Number(payload.triesLimit || payload.phaseRunsLimit || project?.phaseRunsLimit || 4);
      const used = Number(payload.tries || payload.phaseRunsUsed || 0);
      const attempt = used ? `Rodagem ${used}/${limit}.` : "";
      const body = String(payload.message || payload.output || (payload.saved ? "Os testes passaram." : "(sem saída)"));
      if (payload.phase === "change_plan" || payload.change) setChange(payload.change || change);
      if (payload.phaseTransitioned) setPhaseNoticeOpen(true);
      if (payload.phase) {
        setProject((current) => current ? {
          ...current,
          phase: payload.phase,
          phaseRunsUsed: Number(payload.phaseRunsUsed || 0),
          phaseRunsRemaining: Number(payload.phaseRunsRemaining || 0),
          phaseRunsLimit: Number(payload.phaseRunsLimit || limit),
          changeCompleted: Boolean(payload.changeCompleted ?? current.changeCompleted),
          changeExhausted: Boolean(payload.changeExhausted ?? current.changeExhausted),
          showPhaseNotice: payload.phaseTransitioned ? true : current.showPhaseNotice,
        } : current);
      }
      if (payload.blocked) {
        setStatus(payload.message || "Limite de rodagens atingido nesta fase.");
        return;
      }
      setLog((current) => [
        ...current,
        ...(payload.phaseTransitioned ? ["── O DESAFIO MUDOU: nova fase ──"] : []),
        "$ testes ocultos",
        [attempt, body].filter(Boolean).join("\n"),
      ]);
      setStatus(payload.ok ? "" : payload.message || attempt);
    } catch {
      setLog((current) => [...current, "Não foi possível rodar."]);
    } finally {
      setRunning(false);
    }
  }

  async function dismissPhaseNotice() {
    setBusy(true);
    setStatus("");
    try {
      const payload = await saveDraft("lab", { phaseNoticeDismissed: true });
      if (payload?.error) {
        setStatus(payload.error);
        return;
      }
      setPhaseNoticeOpen(false);
      setProject((current) => current ? { ...current, phaseNoticeDismissed: true, showPhaseNotice: false } : current);
    } catch {
      setStatus("Não foi possível salvar a confirmação. Tente novamente.");
    } finally {
      setBusy(false);
    }
  }

  function loadDefense() {
    if (defense.length >= DEFENSE_COUNT) return Promise.resolve();
    if (defenseLoad.current) return defenseLoad.current;
    setDefenseError("");
    const request = (async () => {
      try {
        const initial = await prefetchDefense();
        if (Array.isArray(initial?.defense)) {
          for (const item of initial.defense) {
            addDefenseQuestion(Number(item.id) - 1, item);
          }
        }
        const saved: Record<string, string> = {};
        for (const item of initial?.defensePicks || []) {
          if (/^[1-6]$/.test(String(item.id))) saved[item.id] = item.text || item.option || "";
        }
        setPicks((current) => ({ ...saved, ...current }));
        let payload: DefenseLoadPayload = {};
        let cursor = -1;
        for (let round = 0; round < DEFENSE_LOAD_ATTEMPTS; round += 1) {
          const generation = await fetchGenerationStatus(quizId, { phase: "defense", after: cursor }).catch(() => null);
          const stream = generation?.generation?.stream;
          if (Array.isArray(stream?.items)) {
            for (const raw of stream.items) {
              const question = raw.content as DefenseQuestion | undefined;
              if (question?.id) addDefenseQuestion(raw.slot, question);
              cursor = Math.max(cursor, raw.slot);
            }
          }
          if (allDefenseQuestionsReady()) break;
          if (round % 4 === 3) {
            payload = await loadProject(quizId).catch(() => ({ error: "retry" }));
            for (const item of payload.defense || []) addDefenseQuestion(Number(item.id) - 1, item);
            for (const item of payload.defensePicks || []) {
              if (/^[1-6]$/.test(String(item.id))) saved[item.id] = item.text || item.option || "";
            }
            setPicks((current) => ({ ...saved, ...current }));
            if (allDefenseQuestionsReady()) break;
          }
          setDefenseProgress(`${Object.keys(defenseSlots.current).length} de ${DEFENSE_COUNT} perguntas prontas. Você pode responder enquanto as demais são preparadas.`);
          await new Promise((resolve) => window.setTimeout(resolve, DEFENSE_LOAD_DELAY_MS));
        }
        defenseLoad.current = null;
        if (!allDefenseQuestionsReady()) {
          if (!defenseSlots.current[0]) setDefenseError("A primeira pergunta ainda está sendo preparada. Tente de novo.");
          else setDefenseProgress("As perguntas restantes ainda estão sendo preparadas. Você pode continuar respondendo quando aparecerem.");
          return;
        }
        setDefenseProgress("");
        const allQuestions = Object.keys(defenseSlots.current).map(Number).sort((a, b) => a - b).map((slot) => defenseSlots.current[slot]);
        const existingPicks = allQuestions.map((item) => ({
          id: item.id,
          option: item.kind === "text" ? "" : saved[item.id] || "",
          text: item.kind === "text" ? saved[item.id] || "" : "",
        }));
        if (existingPicks.length === DEFENSE_COUNT && existingPicks.every((item: { text: string; option: string }) => (item.text || item.option).trim())) {
          const finalized = await saveDefense({ quizId, picks: existingPicks, stage: "complete", log });
          if (finalized?.error) {
            setDefenseError(finalized.error || "Não foi possível finalizar a defesa retomada.");
            return;
          }
          router.replace(`/prova/resultado?quiz=${quizId}`);
          return;
        }
        setPicks((current) => ({ ...saved, ...current }));
        const firstMissing = allQuestions.findIndex((item) => !saved[item.id]);
        setDefenseStep(firstMissing < 0 ? 0 : firstMissing);
        setDefenseError("");
      } catch {
        defenseLoad.current = null;
        setDefenseError("Não foi possível montar a defesa.");
      }
    })();
    defenseLoad.current = request;
    return request;
  }

  async function finishDefense() {
    const current = defense[defenseStep];
    if (!current) {
      setStatus("Não foi possível localizar esta pergunta. Recarregue a defesa.");
      return;
    }
    const written = (picks[current.id] || "").trim();
    if (!written) {
      setStatus(current?.kind === "text" ? "Escreva a defesa." : "Escolha uma opção.");
      return;
    }
    const serialized = defense.map((item) => ({
      id: item.id,
      option: item.kind === "text" ? "" : String(picks[item.id] ?? ""),
      text: item.kind === "text" ? String(picks[item.id] ?? "") : "",
    })).filter((item) => item.text.trim() || item.option.trim());
    if (defenseStep < DEFENSE_COUNT - 1) {
      setBusy(true);
      setStatus("Salvando resposta...");
      try {
        const payload = await saveDefense({ quizId, picks: serialized, stage: "draft", log });
        if (payload?.error) {
          setStatus(payload.error || "Não foi possível salvar esta resposta. Tente novamente.");
          return;
        }
        const nextStep = defenseStep + 1;
        if (nextStep < defense.length) {
          setDefenseStep(nextStep);
          setStatus("");
        } else {
          pendingDefenseStep.current = nextStep;
          setStatus("Resposta salva. A próxima pergunta está sendo preparada...");
        }
      } catch {
        setStatus("Não foi possível salvar esta resposta. Tente novamente.");
      } finally {
        setBusy(false);
      }
      return;
    }
    setBusy(true);
    try {
      const payload = await saveDefense({ quizId, picks: serialized, stage: "complete", log });
      if (payload.error) {
        setStatus(payload.error || "Não foi possível registrar a defesa.");
        return;
      }
      router.replace(`/prova/resultado?quiz=${quizId}`);
    } catch {
      setStatus("Não foi possível registrar a defesa.");
    } finally {
      setBusy(false);
    }
  }

  const defenseQuestion = defenseAccepted ? defense[defenseStep] : undefined;
  const changeAvailable = Boolean(change && change !== "O plano mudou.");
  const changeComplete = Boolean(project?.changeCompleted || project?.changeExhausted);
  const briefTabs = [
    { id: "statement", label: "Enunciado" },
    { id: "examples", label: "Exemplos" },
    { id: "files-ai", label: "Arquivos e IA" },
  ] as const;

  function selectBriefTab(tabId: (typeof briefTabs)[number]["id"]) {
    setBriefTab(tabId);
    if (tabId === "files-ai") setHasUnreadAssistantMessage(false);
  }

  function handleBriefTabKeyDown(event: ReactKeyboardEvent<HTMLButtonElement>) {
    const currentIndex = briefTabs.findIndex((tab) => tab.id === briefTab);
    let nextIndex = currentIndex;
    if (event.key === "ArrowRight") nextIndex = (currentIndex + 1) % briefTabs.length;
    else if (event.key === "ArrowLeft") nextIndex = (currentIndex - 1 + briefTabs.length) % briefTabs.length;
    else if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = briefTabs.length - 1;
    else return;
    event.preventDefault();
    selectBriefTab(briefTabs[nextIndex].id);
    document.getElementById(`brief-tab-${briefTabs[nextIndex].id}`)?.focus();
  }

  if (defenseGate && !(defenseAccepted && defense.length)) {
    return (
      <PhaseGate
        step="Próxima fase · Defesa"
        kicker="Defesa"
        title="Como vai ser a defesa."
        lead=""
        points={[
          "São 6 perguntas, cada uma olha um pedaço da prova.",
          "O quiz entra: o que você marcou e por que, sobretudo onde errou.",
          "O debug entra: o que você mudou no código e o que deixou passar.",
          "O laboratório entra: o arquivo que você escreveu e a mudança de plano.",
          "Uma mudança pequena e inesperada no laboratório também é avaliada pelos testes da tarefa.",
          "Suas respostas são salvas ao avançar e podem ser retomadas.",
        ]}
        accepted={defenseAccepted}
        pending={!defense.length}
        error={defenseError}
        loadingText="Preparando defesa… montando perguntas do quiz, debug e laboratório."
        onAgree={() => {
          setDefenseAccepted(true);
          setDefenseError("");
          void loadDefense();
        }}
        onRetry={() => {
          defenseLoad.current = null;
          if (!defenseSlots.current[0]) defensePrefetch.current = null;
          setDefenseError("");
          void loadDefense();
        }}
      />
    );
  }

  return (
    <main className="flow lab-page">
      <div className="wrap">
        <p className="kicker">{defenseQuestion ? `3.3 · Defesa ${defenseStep + 1} de ${DEFENSE_COUNT}` : change && change !== "O plano mudou." ? "3.2 · Mudança do desafio" : `Passo 4 de 4 · ${project?.label || "Laboratório"}`}</p>
        {!defenseQuestion && <h1>{project?.title || "Implemente do zero."}</h1>}
        {!project && <p className="lead">{status}</p>}
        {defenseQuestion && (
          <NoCopy className="plea" as="section">
            <aside className="plea-q">
              <p className="exam-card-kicker">Defesa</p>
              <p className="plea-index">{String(defenseStep + 1).padStart(2, "0")}<span> / {String(DEFENSE_COUNT).padStart(2, "0")}</span></p>
              <h1>{defenseQuestion.ask}</h1>
              <p className="plea-file">{defenseQuestion.file || "a prova inteira"}</p>
              <div className="plea-map">
                {defense.map((item, index) => (
                  <button
                    key={item.id}
                    type="button"
                    className={index === defenseStep ? "is-on" : picks[item.id] ? "is-done" : ""}
                    onClick={() => setDefenseStep(index)}
                  >
                    {String(index + 1).padStart(2, "0")}
                  </button>
                ))}
              </div>
            </aside>
            <div className="plea-a">
              {(defenseQuestion.prompt || defenseQuestion.marked) && (
                <div className="plea-origin">
                  {defenseQuestion.prompt && (
                    <>
                      <p className="exam-card-kicker">Questão</p>
                      <p>{defenseQuestion.prompt}</p>
                    </>
                  )}
                  {defenseQuestion.marked && (
                    <>
                      <p className="exam-card-kicker">Você marcou</p>
                      <p>{defenseQuestion.marked}</p>
                    </>
                  )}
                </div>
              )}
              {defenseQuestion.snippet && (
                <pre className="plea-cite">{defenseQuestion.snippet}</pre>
              )}
              {defenseQuestion.kind === "text" ? (
                <textarea
                  className="plea-input"
                  placeholder="Escreva o que você decidiu e por quê."
                  value={picks[defenseQuestion.id] || ""}
                  onChange={(event) => setPicks((current) => ({ ...current, [defenseQuestion.id]: event.target.value }))}
                />
              ) : (
                <div className="plea-options">
                  {(defenseQuestion.options || []).map((option) => (
                    <button
                      key={option.id}
                      type="button"
                      className={picks[defenseQuestion.id] === option.id ? "is-on" : ""}
                      onClick={() => setPicks((current) => ({ ...current, [defenseQuestion.id]: option.id }))}
                    >
                      {option.text}
                    </button>
                  ))}
                </div>
              )}
              <p className="status">{status || defenseProgress}</p>
              <div className="flow-actions">
                <button className="btn btn-line" type="button" disabled={busy || defenseStep === 0} onClick={() => { setDefenseStep((step) => Math.max(0, step - 1)); setStatus(""); }}>
                  Anterior
                </button>
                <button className="btn btn-primary" type="button" onClick={finishDefense} disabled={busy || (defenseStep === DEFENSE_COUNT - 1 && defense.length < DEFENSE_COUNT)}>
                  {busy ? "Salvando..." : defenseStep === DEFENSE_COUNT - 1 ? (defense.length < DEFENSE_COUNT ? "Preparando perguntas..." : "Encerrar defesa") : defenseStep + 1 < defense.length ? "Próxima" : "Salvar e aguardar próxima"} <span aria-hidden="true">→</span>
                </button>
              </div>
            </div>
          </NoCopy>
        )}
        {project && !defenseQuestion && (
          <>
          {phaseNoticeOpen && (
            <div className="debug-warning lab-phase-notice" role="alert">
              <span>O DESAFIO MUDOU. Leia o novo requisito com cuidado. Seu contador foi zerado: você tem 4 rodagens para adaptar a solução.</span>
              <button className="btn btn-line" type="button" onClick={() => void dismissPhaseNotice()} disabled={busy}>Entendi</button>
            </div>
          )}
          <div className="bench">
            <div className="bench-left">
              <NoCopy className="bench-brief" as="aside" aria-label="Enunciado do desafio">
                <div className="bench-brief-tabs" role="tablist" aria-label="Seções do enunciado">
                  {briefTabs.map((tab) => (
                    <button
                      key={tab.id}
                      id={`brief-tab-${tab.id}`}
                      type="button"
                      role="tab"
                      aria-selected={briefTab === tab.id}
                      aria-controls={`brief-panel-${tab.id}`}
                      tabIndex={briefTab === tab.id ? 0 : -1}
                      onClick={() => selectBriefTab(tab.id)}
                      onKeyDown={handleBriefTabKeyDown}
                    >
                      {tab.label}
                      {tab.id === "files-ai" && hasUnreadAssistantMessage && (
                        <span className="bench-unread-dot" aria-hidden="true" />
                      )}
                    </button>
                  ))}
                </div>
                <div id="brief-panel-statement" className="bench-brief-panel" role="tabpanel" aria-labelledby="brief-tab-statement" tabIndex={0} hidden={briefTab !== "statement"}>
                    <p className="exam-card-kicker">O que entregar</p>
                    <p className="bench-lead">
                      Comece com o arquivo vazio e implemente a função pedida. Rodar dispara 3 testes ocultos. Você tem até 4 rodagens no objetivo e mais 4 quando o requisito mudar. Print da resposta não passa.
                    </p>
                    {project.scenario && <p>{project.scenario}</p>}
                    <p>{project.brief}</p>
                    {project.client && Object.values(project.client).some(Boolean) && (
                      <section className="bench-client" aria-label="Contexto do cliente">
                        {project.client.sistema && <p><strong>Sistema:</strong> {project.client.sistema}</p>}
                        {project.client.o_que_o_cliente_quer && <p><strong>Pedido do cliente:</strong> {project.client.o_que_o_cliente_quer}</p>}
                        {project.client.desafio && <p><strong>Desafio:</strong> {project.client.desafio}</p>}
                        {project.client.uso_no_mundo_real && <p><strong>Uso real:</strong> {project.client.uso_no_mundo_real}</p>}
                      </section>
                    )}
                </div>
                <div id="brief-panel-examples" className="bench-brief-panel" role="tabpanel" aria-labelledby="brief-tab-examples" tabIndex={0} hidden={briefTab !== "examples"}>
                    {!!project.examples?.length && (
                      <section className="bench-examples" aria-label="Exemplos de entrada e saída">
                        <p className="exam-card-kicker">Exemplos</p>
                        {project.examples.map((example, index) => (
                          <article key={`${index}-${example.input}`}>
                            <p><strong>{index === 0 ? "Simples" : "Caso de borda"}</strong></p>
                            <p><strong>Entrada:</strong><code className="bench-example-code">{example.input}</code></p>
                            <p><strong>Saída:</strong><code className="bench-example-code">{example.output}</code></p>
                            <p>{example.reasoning}</p>
                          </article>
                        ))}
                      </section>
                    )}
                </div>
                <div id="brief-panel-files-ai" className="bench-brief-panel bench-files-panel" role="tabpanel" aria-labelledby="brief-tab-files-ai" tabIndex={0} hidden={briefTab !== "files-ai"}>
                  <div className="bench-files-content">
                    {change && change !== "O plano mudou." && (
                      <div className="bench-change">
                        <p className="exam-card-kicker">Mudança do desafio</p>
                        <p>{change}</p>
                        {!!project.changeAcceptance?.length && (
                          <ul className="bench-checks">
                            {project.changeAcceptance.map((item) => <li key={item}>{item}</li>)}
                          </ul>
                        )}
                      </div>
                    )}
                    {!!project.pieces?.length && (
                      <ol className="bench-pieces">
                        {project.pieces.map((piece, index) => (
                          <li key={piece.name}>
                            <span>{String(index + 1).padStart(2, "0")}</span>
                            <div>
                              <strong>{piece.file || piece.name}</strong>
                              <p className={piece.function ? "bench-signature-wrap" : undefined}>
                                {piece.function
                                  ? <code className="bench-signature">{`${piece.function}(${(piece.variables || []).join(", ")})`}</code>
                                  : piece.job}
                              </p>
                              {piece.must && <p>{piece.must}</p>}
                            </div>
                          </li>
                        ))}
                      </ol>
                    )}
                    <ul className="bench-checks">
                      {project.acceptance.map((item) => <li key={item}>{item}</li>)}
                    </ul>
                  </div>
                  <NoCopy className="bench-chat" as="aside" aria-label="IA do laboratório">
                    <div className="bench-ask-head">
                      <span className="bench-token-label" title="Limite de uso da IA nesta etapa">IA · Tokens usados</span>
                      <span>{Math.min(tokens, tokenLimit).toLocaleString("pt-BR")} / {tokenLimit.toLocaleString("pt-BR")}</span>
                    </div>
                    <div className="helper-log">
                      {chat.length === 0 && !asking && (
                        <p className="helper-line">Peça uma peça. A resposta vem curta.</p>
                      )}
                      {chat.map((line, index) => (
                        <p className={line.role === "user" ? "helper-line is-you" : "helper-line"} key={`${line.role}-${index}`}>
                          <strong>{line.role === "user" ? "Você" : "IA"}</strong>
                          {line.text}
                        </p>
                      ))}
                    </div>
                    {asking && <p className="lab-wait">{WAITING[waitIndex]}</p>}
                    {tokens >= tokenLimit && <p className="lab-wait">Limite atingido. Você perdeu o uso da IA nesta prova.</p>}
                    <form
                      className="bench-compose copy-ok"
                      onSubmit={(event) => {
                        event.preventDefault();
                        ask();
                      }}
                    >
                      <textarea
                        value={draft}
                        disabled={tokens >= tokenLimit}
                        placeholder="Peça a próxima peça"
                        onChange={(event) => setDraft(event.target.value)}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" && !event.shiftKey) {
                            event.preventDefault();
                            ask();
                          }
                        }}
                      />
                      <button className="btn btn-primary" type="submit" disabled={asking || busy || tokens >= tokenLimit}>
                        {asking ? "..." : "Pedir"}
                      </button>
                    </form>
                  </NoCopy>
                </div>
              </NoCopy>
            </div>
            <section className="bench-stage">
                <div className="ide-bar">
                  <span>Montagem</span>
                  <span>{files.length ? `${files.length} arquivos` : (project.languages || []).join(" · ")}</span>
                </div>
                <div className="bench-tabs" role="tablist">
                  {files.map((file, index) =>
                    editing === index ? (
                      <input
                        key={`edit-${index}`}
                        className="bench-rename"
                        value={rename}
                        autoFocus
                        aria-label="Novo nome"
                        onChange={(event) => setRename(event.target.value)}
                        onBlur={() => commitRename(index)}
                        onKeyDown={(event) => {
                          if (event.key === "Enter") {
                            event.preventDefault();
                            commitRename(index);
                          }
                          if (event.key === "Escape") setEditing(null);
                        }}
                      />
                    ) : (
                      <button
                        key={`${file.name}-${index}`}
                        type="button"
                        role="tab"
                        className={index === open ? "is-on" : ""}
                        aria-selected={index === open}
                        onClick={() => setOpen(index)}
                        onDoubleClick={() => {
                          setOpen(index);
                          setEditing(index);
                          setRename(file.name);
                        }}
                      >
                        {file.name}
                        {index === open && (
                          <span
                            className="bench-x"
                            onClick={(event) => {
                              event.stopPropagation();
                              setFiles((current) => current.filter((_, item) => item !== index));
                              setOpen(0);
                            }}
                          >
                            ×
                          </span>
                        )}
                      </button>
                    ),
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      const name = `arquivo-${files.length + 1}.py`;
                      setFiles((current) => [...current, { name, code: "" }]);
                      setOpen(files.length);
                      setEditing(files.length);
                      setRename(name);
                    }}
                  >
                    Novo
                  </button>
                </div>
                <textarea
                  className="bench-code copy-ok"
                  spellCheck={false}
                  value={files[open]?.code || ""}
                  placeholder="Escreva aqui a função pedida no enunciado. Peça peças à IA ao lado."
                  onChange={(event) => {
                    const value = event.target.value;
                    setFiles((current) => {
                      if (!current.length) return [{ name: "main.py", code: value }];
                      return current.map((file, index) => (index === open ? { ...file, code: value } : file));
                    });
                  }}
                  onKeyDown={(event) => {
                    handleCodeTabKey(event, {
                      value: files[open]?.code || "",
                      hint: files[open]?.name || project.language || project.languages?.[0],
                      onChange: (nextValue) => {
                        setFiles((current) => {
                          if (!current.length) return [{ name: "main.py", code: nextValue }];
                          return current.map((file, index) => (index === open ? { ...file, code: nextValue } : file));
                        });
                      },
                    });
                  }}
                />
                <div className="bench-terminal copy-ok">
                  <div className="lab-phase-status" aria-live="polite">
                    <span className="lab-phase-badge">{project.phase === "change_plan" ? "Mudança do desafio" : "Desafio inicial"}</span>
                    <span>Rodagens restantes: {project.phaseRunsRemaining ?? 4}/{project.phaseRunsLimit ?? 4}</span>
                  </div>
                  <p className="bench-terminal-label">Terminal</p>
                  <div className="terminal-log">
                    {log.length === 0 && <p className="terminal-hint">A saída de cada comando aparece aqui.</p>}
                    {log.map((line, index) => (
                      <p key={`${index}-${line.slice(0, 12)}`} className={line.startsWith("$ ") ? "terminal-cmd" : "terminal-out"}>
                        {line}
                      </p>
                    ))}
                  </div>
                  <form
                    className="terminal-line"
                    onSubmit={(event) => {
                      event.preventDefault();
                      void runTests();
                    }}
                  >
                    <span>$</span>
                    <input
                      value={command}
                      aria-label="Comando"
                      placeholder="python entrada.py"
                      onChange={(event) => setCommand(event.target.value)}
                      disabled={running}
                    />
                    <button type="submit" disabled={running || busy}>
                      {running ? "..." : "Rodar"}
                    </button>
                  </form>
                </div>
              <p className="status">{status}</p>
              <div className="flow-actions bench-go">
                <button
                  className="btn btn-primary"
                  type="button"
                  onClick={() => {
                    if (changeAvailable && !changeComplete) {
                      setStatus("Implemente a mudança e rode os testes antes de ir para a defesa.");
                      return;
                    }
                    if (changeAvailable) {
                      setStatus("");
                      setDefenseError("");
                      setDefenseGate(true);
                      setDefenseAccepted(false);
                      setDefenseError("");
                      void prefetchDefense();
                      return;
                    }
                    setStatus("Use Rodar. Cada execução conta uma das 4 tentativas.");
                  }}
                  disabled={busy || phaseNoticeOpen}
                >
                  {changeAvailable ? (changeComplete ? "Ir para a defesa" : "Concluir a mudança") : "Continuar"} <span aria-hidden="true">→</span>
                </button>
              </div>
            </section>
          </div>
          </>
        )}
      </div>
    </main>
  );
}

export default function ProjectPage() {
  return (
    <Suspense fallback={<main className="flow"><div className="wrap"><p>Abrindo o laboratório.</p></div></main>}>
      <ProjectScreen />
    </Suspense>
  );
}
