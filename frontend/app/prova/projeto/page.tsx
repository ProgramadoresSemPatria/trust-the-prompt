"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { preloadLab } from "@/lib/lab-preload";
import { userId } from "@/lib/user-id";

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
  const [defense, setDefense] = useState<{ id: string; ask: string; kind?: string; cite?: string; context?: string; file?: string; options?: { id: string; text: string }[] }[]>([]);
  const [defenseStep, setDefenseStep] = useState(0);
  const [picks, setPicks] = useState<Record<string, string>>({});
  const [tokens, setTokens] = useState(0);
  const [tokenLimit, setTokenLimit] = useState(5000);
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
    if (!quizId) {
      setStatus("O debug ainda não foi enviado.");
      return;
    }
    let cancel = false;
    preloadLab(quizId).then((payload) => {
        if (cancel) return;
        if (payload.error) {
          setStatus(payload.error);
          return;
        }
        setProject(payload);
        setChat(payload.chat || []);
        setChange(payload.change || "");
        setTokens(payload.tokens || 0);
        setTokenLimit(payload.tokenLimit || 5000);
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

  async function ask() {
    const message = draft.trim();
    if (!message || asking || tokens >= tokenLimit) return;
    setAsking(true);
    setWaitIndex(0);
    setDraft("");
    setChat((current) => [...current, { role: "user", text: message }]);
    try {
      const response = await fetch("/api/project/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ quizId, message, files }),
      });
      const payload = await response.json();
      if (typeof payload.tokens === "number") setTokens(payload.tokens);
      if (!response.ok || payload.error) {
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

  async function runCommand() {
    const line = command.trim();
    if (!line || running) return;
    setRunning(true);
    setLog((current) => [...current, `$ ${line}`]);
    setCommand("");
    try {
      const response = await fetch("/api/project/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ files, command: line }),
      });
      const payload = await response.json();
      setLog((current) => [...current, payload.output || payload.error || "(sem saída)"]);
    } catch {
      setLog((current) => [...current, "Não foi possível rodar."]);
    } finally {
      setRunning(false);
    }
  }

  async function deliver() {
    setBusy(true);
    try {
      const response = await fetch("/api/project/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ quizId, userId: userId(), files, final: Boolean(change) && change !== "O plano mudou." }),
      });
      const payload = await response.json();
      if (!response.ok || payload.error) {
        setStatus(payload.error || "Não foi possível registrar.");
        return;
      }
      if (!change) {
        setChange(payload.change || "");
        setStatus(payload.change ? "" : "O plano novo não chegou.");
        return;
      }
      if (Array.isArray(payload.defense)) {
        setDefense(payload.defense);
        setDefenseStep(0);
        setStatus("");
        return;
      }
      router.replace("/home");
    } catch {
      setStatus("Não foi possível registrar.");
    } finally {
      setBusy(false);
    }
  }

  async function finishDefense() {
    const current = defense[defenseStep];
    const written = (picks[current.id] || "").trim();
    if (!current || !written) {
      setStatus(current?.kind === "text" ? "Escreva a defesa." : "Escolha uma opção.");
      return;
    }
    if (defenseStep < defense.length - 1) {
      setDefenseStep((step) => step + 1);
      setStatus("");
      return;
    }
    setBusy(true);
    try {
      const response = await fetch("/api/project/defense", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          quizId,
          userId: userId(),
          picks: defense.map((item) => ({
            id: item.id,
            option: item.kind === "text" ? "" : picks[item.id],
            text: item.kind === "text" ? picks[item.id] : "",
          })),
        }),
      });
      const payload = await response.json();
      if (!response.ok || payload.error) {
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

  const defenseQuestion = defense[defenseStep];

  return (
    <main className="flow lab-page">
      <div className="wrap">
        <p className="kicker">{defenseQuestion ? `3.3 · Defesa ${defenseStep + 1} de ${defense.length}` : change && change !== "O plano mudou." ? "3.2 · Mudança de plano" : `Passo 4 de 4 · ${project?.label || "Laboratório"}`}</p>
        {!defenseQuestion && <h1>{project?.title || "Monte as peças."}</h1>}
        {!project && <p className="lead">{status}</p>}
        {defenseQuestion && (
          <section className="defense">
            <p className="defense-file">{defenseQuestion.file || "arquivo"}</p>
            {(defenseQuestion.context || defenseQuestion.cite) && (
              <pre className="defense-cite">{defenseQuestion.context || defenseQuestion.cite}</pre>
            )}
            <h1>{defenseQuestion.ask}</h1>
            {defenseQuestion.kind === "text" ? (
              <textarea
                className="defense-input"
                placeholder="Defenda essa escolha."
                value={picks[defenseQuestion.id] || ""}
                onChange={(event) => setPicks((current) => ({ ...current, [defenseQuestion.id]: event.target.value }))}
              />
            ) : (
              <div className="lab-options">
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
              <button className="btn btn-primary" type="button" onClick={finishDefense} disabled={busy}>
                {defenseStep < defense.length - 1 ? "Próxima" : "Encerrar defesa"} <span aria-hidden="true">→</span>
              </button>
            </div>
          </section>
        )}
        {project && !defenseQuestion && (
          <div className="lab">
            <div className="lab-work">
              <section className={change ? "lab-card lab-change" : "lab-card"}>
                <p className="exam-card-kicker">{change ? "O plano mudou" : "Cenário"}</p>
                {change ? <p className="lab-scenario">{change}</p> : (
                  <>
                    {project.scenario && <p className="lab-scenario">{project.scenario}</p>}
                    <p>{project.brief}</p>
                  </>
                )}
              </section>
              {!change && !!project.pieces?.length && (
                <ol className="lab-pieces">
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
              {!change && (
                <ul className="lab-checks">
                  {project.acceptance.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              )}
              <section className="lab-editor">
                <div className="ide-bar">
                  <span>Montagem</span>
                  <span>{files.length ? `${files.length} arquivos` : (project.languages || []).join(" · ")}</span>
                </div>
                <div className="lab-tabs" role="tablist">
                  {files.map((file, index) =>
                    editing === index ? (
                      <input
                        key={`edit-${index}`}
                        className="lab-rename"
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
                            className="lab-x"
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
                  className="codepad"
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
                <div className="terminal">
                  <p>terminal · python, node ou go, e o arquivo</p>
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
                      runCommand();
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
                    <button type="submit" disabled={running || !command.trim()}>
                      {running ? "..." : "Rodar"}
                    </button>
                  </form>
                </div>
              </section>
              <p className="status">{status}</p>
              <div className="flow-actions">
                <button className="btn btn-primary" type="button" onClick={deliver} disabled={busy}>
                  {change && change !== "O plano mudou." ? "Ir para a defesa" : "Continuar"} <span aria-hidden="true">→</span>
                </button>
              </div>
            </div>
            <aside className="lab-chat" aria-label="IA do laboratório">
              <div className="ide-bar">
                <span>IA</span>
                <span>{Math.min(tokens, tokenLimit).toLocaleString("pt-BR")} / {tokenLimit.toLocaleString("pt-BR")} tokens</span>
              </div>
              <div className="helper-log">
                {chat.length === 0 && !asking && (
                  <p className="helper-line">Manda uma ideia. Ela faz e sugere o próximo passo.</p>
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
                className="helper-compose"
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
            </aside>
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
