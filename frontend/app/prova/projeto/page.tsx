"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { NoCopy } from "@/components/no-copy";
import { PhaseGate } from "@/components/phase-gate";
import { chatProject, preloadLab, progress, saveDefense, saveDraft, saveProject } from "@/lib/api";
import { accessToken, loginUrl } from "@/lib/auth";
import { examPath, rememberExam } from "@/lib/exam-session";

const WAITING = ["Pensando...", "Raciocinando...", "Projetando...", "Escrevendo os arquivos...", "Revisando a sugestão..."];

type Source = { name: string; code: string };
type Line = { role: string; text: string };
type Piece = { name: string; job?: string; file?: string; function?: string; variables?: string[]; must?: string };

type Project = {
  title: string;
  scenario?: string;
  brief: string;
  pieces?: Piece[];
  acceptance: string[];
  label?: string;
  languages?: string[];
  chat?: Line[];
};

function ProjectScreen() {
  const router = useRouter();
  const params = useSearchParams();
  const quizId = params.get("quiz") || "";
  const [status, setStatus] = useState("Abrindo o laboratório.");
  const [change, setChange] = useState("");
  const [defense, setDefense] = useState<{ id: string; ask: string; kind?: string; cite?: string; context?: string; prompt?: string; marked?: string; snippet?: string; file?: string; options?: { id: string; text: string }[] }[]>([]);
  const [defenseStep, setDefenseStep] = useState(0);
  const [defenseGate, setDefenseGate] = useState(false);
  const [defenseAccepted, setDefenseAccepted] = useState(false);
  const [defenseError, setDefenseError] = useState("");
  const defenseLoad = useRef<Promise<void> | null>(null);
  const [picks, setPicks] = useState<Record<string, string>>({});
  const [tokens, setTokens] = useState(0);
  const [tokenLimit, setTokenLimit] = useState(7000);
  const [busy, setBusy] = useState(false);
  const [project, setProject] = useState<Project | null>(null);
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
        return preloadLab(quizId);
      }).then((payload) => {
        if (cancel || !payload) return;
        if (payload.error) {
          setStatus(payload.error);
          return;
        }
        setProject(payload);
        setChat(payload.chat || []);
        setChange(payload.change || "");
        setTokens(payload.tokens || 0);
        setTokenLimit(payload.tokenLimit || 7000);
        if (Array.isArray(payload.files) && payload.files.length) {
          setFiles(payload.files);
          setOpen(0);
          setRename(payload.files[0]?.name || "");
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
    if (running || busy || (change && change !== "O plano mudou.")) return;
    setRunning(true);
    setStatus("");
    try {
      const payload = await saveProject({ quizId, files, final: false });
      const limit = Number(payload.triesLimit || 4);
      const used = Number(payload.tries || 0);
      const attempt = used ? `Tentativa ${used} de ${limit}.` : "";
      const body = String(payload.output || payload.error || (payload.saved ? "Os testes passaram." : "(sem saída)"));
      setLog((current) => [...current, "$ testes ocultos", [attempt, body].filter(Boolean).join("\n")]);
      if (payload.change) {
        setChange(payload.change || "");
        setStatus(payload.exhausted ? `${attempt} As tentativas acabaram. A prova segue para a mudança de plano.` : "");
      } else if (payload.error) {
        setStatus(attempt);
      }
    } catch {
      setLog((current) => [...current, "Não foi possível rodar."]);
    } finally {
      setRunning(false);
    }
  }

  function loadDefense() {
    if (defense.length) return Promise.resolve();
    if (defenseLoad.current) return defenseLoad.current;
    setDefenseError("");
    const request = saveProject({ quizId, files, final: true })
      .then((payload) => {
        defenseLoad.current = null;
        if (payload.error || !Array.isArray(payload.defense) || payload.defense.length === 0) {
          setDefenseError("A defesa não veio. Tente de novo.");
          return;
        }
        setDefense(payload.defense);
        const saved: Record<string, string> = {};
        for (const item of payload.defensePicks || []) saved[item.id] = item.text || item.option || "";
        setPicks(saved);
        const firstMissing = payload.defense.findIndex((item: { id: string }) => !saved[item.id]);
        setDefenseStep(firstMissing < 0 ? 0 : firstMissing);
        setDefenseError("");
      })
      .catch(() => {
        defenseLoad.current = null;
        setDefenseError("Não foi possível montar a defesa.");
      });
    defenseLoad.current = request;
    return request;
  }

  async function finishDefense() {
    const current = defense[defenseStep];
    const written = (picks[current.id] || "").trim();
    if (!current || !written) {
      setStatus(current?.kind === "text" ? "Escreva a defesa." : "Escolha uma opção.");
      return;
    }
    const serialized = defense.map((item) => ({
      id: item.id,
      option: item.kind === "text" ? "" : picks[item.id],
      text: item.kind === "text" ? picks[item.id] : "",
    })).filter((item) => item.text.trim() || item.option.trim());
    if (defenseStep < defense.length - 1) {
      try {
        await saveDefense({ quizId, picks: serialized, stage: "draft", log });
      } catch {
        setStatus("Não foi possível salvar esta resposta. Tente novamente.");
        return;
      }
      setDefenseStep((step) => step + 1);
      setStatus("");
      return;
    }
    setBusy(true);
    try {
      const baseQuestions = defense.filter((item) => !item.id.startsWith("f"));
      const isBaseDefense = defenseStep < baseQuestions.length;
      const payload = await saveDefense({ quizId, picks: serialized, stage: isBaseDefense ? "base" : "complete", log });
      if (payload.error) {
        setStatus(payload.error || "Não foi possível registrar a defesa.");
        return;
      }
      if (isBaseDefense && Array.isArray(payload.followups) && payload.followups.length) {
        setDefense((current) => [...current, ...payload.followups]);
        setDefenseStep(baseQuestions.length);
        setStatus("");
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
  const baseDefenseCount = defense.filter((item) => !item.id.startsWith("f")).length;
  const enteringFollowups = Boolean(defenseQuestion && defenseStep === baseDefenseCount - 1);

  if (defenseGate && !(defenseAccepted && defense.length)) {
    return (
      <PhaseGate
        step="Próxima fase · Defesa"
        kicker="Defesa"
        title="Como vai ser a defesa."
        lead=""
        points={[
          "São várias perguntas, não uma. Cada uma olha um pedaço da prova.",
          "O quiz entra: o que você marcou e por que, sobretudo onde errou.",
          "O debug entra: o que você mudou no código e o que deixou passar.",
          "O laboratório entra: o arquivo que você escreveu e a mudança de plano.",
          "Depois, você recebe perguntas adicionais baseadas no que respondeu.",
          "Uma mudança pequena e inesperada no laboratório também é avaliada pelos testes da tarefa.",
          "Suas respostas são salvas ao avançar e podem ser retomadas.",
        ]}
        accepted={defenseAccepted}
        pending={!defense.length}
        error={defenseError}
        loadingText="A defesa está sendo montada com o quiz, o debug e o laboratório."
        onAgree={() => setDefenseAccepted(true)}
        onRetry={() => {
          defenseLoad.current = null;
          setDefenseError("");
          void loadDefense();
        }}
      />
    );
  }

  return (
    <main className="flow lab-page">
      <div className="wrap">
        <p className="kicker">{defenseQuestion ? `3.3 · Defesa ${defenseStep + 1} de ${defense.length}` : change && change !== "O plano mudou." ? "3.2 · Mudança de plano" : `Passo 4 de 4 · ${project?.label || "Laboratório"}`}</p>
        {!defenseQuestion && <h1>{project?.title || "Monte as peças."}</h1>}
        {!project && <p className="lead">{status}</p>}
        {defenseQuestion && (
          <NoCopy className="plea" as="section">
            <aside className="plea-q">
              <p className="exam-card-kicker">Defesa</p>
              <p className="plea-index">{String(defenseStep + 1).padStart(2, "0")}<span> / {String(defense.length).padStart(2, "0")}</span></p>
              {defenseQuestion.id.startsWith("f") && <p className="exam-card-kicker">Pergunta de aprofundamento</p>}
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
              <p className="status">{status}</p>
              <div className="flow-actions">
                <button className="btn btn-line" type="button" disabled={defenseStep === 0} onClick={() => setDefenseStep((step) => Math.max(0, step - 1))}>
                  Anterior
                </button>
                <button className="btn btn-primary" type="button" onClick={finishDefense} disabled={busy}>
                  {defenseStep < defense.length - 1 ? "Próxima" : enteringFollowups ? "Ir para perguntas adicionais" : "Encerrar defesa"} <span aria-hidden="true">→</span>
                </button>
              </div>
            </div>
          </NoCopy>
        )}
        {project && !defenseQuestion && (
          <div className="bench">
            <NoCopy className="bench-brief" as="aside">
              <p className="exam-card-kicker">O que entregar</p>
              <p className="bench-lead">
                Escreva o código no campo escuro. Continuar dispara 3 testes ocultos na função, com 4 tentativas. Se não passar, a prova segue para a mudança de plano. Print da resposta não passa. Um arquivo vazio não conta.
              </p>
              {project.scenario && <p>{project.scenario}</p>}
              <p>{project.brief}</p>
              {change && change !== "O plano mudou." && (
                <div className="bench-change">
                  <p className="exam-card-kicker">O plano mudou</p>
                  <p>{change}</p>
                </div>
              )}
              {!!project.pieces?.length && (
                <ol className="bench-pieces">
                  {project.pieces.map((piece, index) => (
                    <li key={piece.name}>
                      <span>{String(index + 1).padStart(2, "0")}</span>
                      <div>
                        <strong>{piece.file || piece.name}</strong>
                        <p>
                          {piece.function
                            ? `${piece.function}(${(piece.variables || []).join(", ")})`
                            : piece.job}
                        </p>
                        {piece.must && <p>{piece.must}</p>}
                      </div>
                    </li>
                  ))}
                </ol>
              )}
              <ul className="bench-checks">
                {project.acceptance.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </NoCopy>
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
                  placeholder=""
                  onChange={(event) => {
                    const value = event.target.value;
                    setFiles((current) => {
                      if (!current.length) return [{ name: "main.py", code: value }];
                      return current.map((file, index) => (index === open ? { ...file, code: value } : file));
                    });
                  }}
                />
                <div className="bench-terminal copy-ok">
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
                    <button type="submit" disabled={running || busy || Boolean(change && change !== "O plano mudou.")}>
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
                    if (change && change !== "O plano mudou.") {
                      setStatus("");
                      setDefenseError("");
                      setDefenseGate(true);
                      void loadDefense();
                      return;
                    }
                    setStatus("Use Rodar. Cada execução conta uma das 4 tentativas.");
                  }}
                  disabled={busy}
                >
                  {change && change !== "O plano mudou." ? "Ir para a defesa" : "Continuar"} <span aria-hidden="true">→</span>
                </button>
              </div>
            </section>
            <NoCopy className="bench-chat" as="aside" aria-label="IA do laboratório">
              <div className="bench-ask-head">
                <span>IA</span>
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
