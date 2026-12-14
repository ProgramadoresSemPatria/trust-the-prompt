"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { AccountBar } from "@/components/account-bar";
import { InternalBackButton } from "@/components/navigation/route-history";
import {
  completeStudyStep,
  fetchStudyResource,
  fetchStudyStatus,
  fetchStudyTrail,
  finishStudyReview,
  generateStudyTrail,
  gradeStudyCheckpoint,
  setStudyHours,
} from "@/lib/api";
import { accessToken, loginUrl } from "@/lib/auth";

type Step = {
  id: string;
  type: string;
  title: string;
  resource_slug: string;
  duration_min: number;
  locked?: boolean;
  status?: string;
  score?: number | null;
};

type Module = {
  id: string;
  theme: string;
  kind: string;
  score: number;
  target: number;
  goal: string;
  status: string;
  confidence?: string;
  steps: Step[];
};

type Trail = {
  message: string;
  strengths: string[];
  priorities: string[];
  weeks: number;
  weekly_hours: number;
  progress: number;
  modules: Module[];
  next?: (Step & { theme?: string }) | null;
  reviews?: { id: string; resource_slug: string; interval_day: number }[];
  checkpoint?: { score: number; passed: boolean };
};

type Resource = {
  slug: string;
  kind: string;
  title: string;
  summary: string;
  body: string;
  duration_min: number;
  extra?: {
    cards?: { front: string; back: string }[];
    questions?: { prompt: string; choices: string[] }[];
    key_points?: string[];
  };
};

const KIND_LABEL: Record<string, string> = {
  diagnose: "Diagnóstico",
  concept: "Aula",
  reading: "Leitura",
  flashcards: "Flashcards",
  practice: "Prática",
  checkpoint: "Checkpoint",
  reinforce: "Reforço",
  project: "Desafio",
  video: "Aula",
};

function displayResourceTitle(title: string) {
  return title.replace(/^Vídeo\b/i, "Aula");
}

function statusOf(value?: string) {
  if (value === "done") return "Concluído";
  if (value === "locked") return "Bloqueado";
  if (value === "open") return "Em andamento";
  return "A fazer";
}

export default function TrilhaPage() {
  const [state, setState] = useState("loading");
  const [trail, setTrail] = useState<Trail | null>(null);
  const [error, setError] = useState("");
  const [hours, setHours] = useState(5);
  const [open, setOpen] = useState<Step | null>(null);
  const [resource, setResource] = useState<Resource | null>(null);
  const [flip, setFlip] = useState(0);
  const [showBack, setShowBack] = useState(false);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [openModuleId, setOpenModuleId] = useState<string | null>(null);
  const moduleChoiceMadeRef = useRef(false);
  const primaryActionRef = useRef<HTMLButtonElement | null>(null);
  const modalReturnFocusRef = useRef<HTMLElement | null>(null);

  function applyTrail(payload: Trail) {
    setTrail(payload);
    setHours(payload.weekly_hours || 5);
    if (!moduleChoiceMadeRef.current) {
      setOpenModuleId(
        payload.modules.find((module) => module.status === "open")?.id ||
        payload.modules.find((module) => module.status !== "locked")?.id ||
        null,
      );
    }
    setState("ready");
  }

  async function loadTrail() {
    setError("");
    setState("loading");
    const payload = await fetchStudyTrail();
    if (payload?.code === "member_required" || payload?.error?.includes("Membro")) {
      setState("paywall");
      return;
    }
    if (payload?.code === "need_exam" || payload?.error?.includes("avaliação")) {
      setState("need_exam");
      return;
    }
    if (payload.error) {
      setError(payload.error);
      setState("error");
      return;
    }
    applyTrail(payload);
  }

  useEffect(() => {
    if (!accessToken()) {
      window.location.href = loginUrl("/trilha");
      return;
    }
    fetchStudyStatus().then((payload) => {
      if (payload.error) {
        setError(payload.error);
        setState("error");
        return;
      }
      if (payload.state === "paywall") {
        setState("paywall");
        return;
      }
      if (payload.state === "need_exam") {
        setState("need_exam");
        return;
      }
      void loadTrail();
    });
  }, []);

  useEffect(() => {
    if (!open || !resource) return;
    primaryActionRef.current?.focus();
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(null);
    }
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      modalReturnFocusRef.current?.focus();
      modalReturnFocusRef.current = null;
    };
  }, [open, resource]);

  async function openStep(step: Step) {
    if (step.locked) return;
    if (typeof document !== "undefined" && document.activeElement instanceof HTMLElement) {
      modalReturnFocusRef.current = document.activeElement;
    }
    setBusy(true);
    setNote("");
    setAnswers({});
    setFlip(0);
    setShowBack(false);
    const payload = await fetchStudyResource(step.resource_slug);
    setBusy(false);
    if (payload.error) {
      setNote(payload.error);
      return;
    }
    setResource(payload);
    setOpen(step);
  }

  async function markDone() {
    if (!open) return;
    setBusy(true);
    const payload = await completeStudyStep(open.id);
    setBusy(false);
    if (payload.error) {
      setNote(payload.error);
      return;
    }
    applyTrail(payload);
    setOpen(null);
    setResource(null);
  }

  async function sendCheckpoint() {
    if (!open || !resource?.extra?.questions) return;
    const list = resource.extra.questions.map((_, index) => answers[index] ?? -1);
    setBusy(true);
    const payload = await gradeStudyCheckpoint(open.id, list);
    setBusy(false);
    if (payload.error) {
      setNote(payload.error);
      return;
    }
    applyTrail(payload);
    setNote(
      payload.checkpoint?.passed
        ? `Checkpoint ${payload.checkpoint.score}%. Próximo módulo liberado.`
        : `Checkpoint ${payload.checkpoint?.score}%. Ficou um reforço com material diferente. Tente de novo.`,
    );
    if (payload.checkpoint?.passed) {
      setOpen(null);
      setResource(null);
    }
  }

  const cards = resource?.extra?.cards || [];
  const questions = resource?.extra?.questions || [];
  const videoDescription = resource?.summary || resource?.body.split("\n\n")[0] || "";
  const videoSupplement = resource?.body
    .split("\n\n")
    .filter((paragraph) => paragraph.trim() && paragraph.trim() !== videoDescription) || [];
  const next = trail?.next;
  const blurModules = useMemo(
    () => ["Arquitetura", "Testes", "API e contrato", "Segurança", "Performance"].map((name, index) => ({ name, n: index + 1 })),
    [],
  );
  const renderModule = (module: Module, index: number) => (
    <li key={module.id} className={`trail-mod is-${module.status} ${openModuleId === module.id ? "is-expanded" : ""}`}>
      <button
        className="trail-module-toggle"
        type="button"
        aria-expanded={openModuleId === module.id}
        aria-controls={`trail-module-${index}`}
        onClick={() => {
          moduleChoiceMadeRef.current = true;
          setOpenModuleId((current) => current === module.id ? null : module.id);
        }}
      >
        <span className="trail-module-number">{String(index + 1).padStart(2, "0")}</span>
        <span className="trail-module-main">
          <strong>{module.theme}</strong>
          <span className="trail-module-goal">{module.goal}{module.kind === "review" ? " · opcional" : ""}</span>
        </span>
        <span className="trail-module-state">{statusOf(module.status)}</span>
        <span className="trail-module-count">{module.steps.filter((step) => step.status === "done").length}/{module.steps.length} etapas</span>
        <span className="trail-module-chevron" aria-hidden="true">{openModuleId === module.id ? "−" : "+"}</span>
      </button>
      <div id={`trail-module-${index}`} className="trail-module-content" hidden={openModuleId !== module.id}>
        {module.status !== "locked" && module.confidence === "baixa" ? <p className="trail-module-note">Poucas questões na prova.</p> : null}
        {module.status !== "locked" ? (
          <ul className="trail-step-list">
            {module.steps.map((step) => {
              const locked = Boolean(step.locked || module.status === "locked");
              const done = step.status === "done";
              return (
                <li key={step.id} className={`${locked ? "is-locked" : ""} ${done ? "is-done" : ""}`}>
                  <span className="trail-step-icon" aria-hidden="true">{done ? "✓" : locked ? "🔒" : "●"}</span>
                  <span className="trail-step-name">{KIND_LABEL[step.type] || step.type}</span>
                  <span className="trail-step-duration">
                    {step.duration_min} min{step.score != null ? ` · ${Math.round(step.score)}%` : ""}
                  </span>
                  {!locked ? (
                    <button type="button" className="trail-step-open" onClick={() => void openStep(step)} disabled={busy}>
                      Abrir
                    </button>
                  ) : (
                    <span className="trail-step-locked-label">Bloqueado</span>
                  )}
                </li>
              );
            })}
          </ul>
        ) : null}
      </div>
    </li>
  );

  return (
    <main className="flow exam trail-page">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <div className="exam-bar-brand-group">
            <a className="logo" href="/home">
              <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
              Trust the Prompt
            </a>
            <InternalBackButton />
          </div>
          <div className="exam-bar-meta">
            <a className="exam-nav-pill" href="/ranking">Ranking</a>
            <AccountBar compact />
          </div>
        </div>
      </header>
      <div className="wrap trail-wrap">
        {state === "loading" ? (
          <section className="trail-empty">
            <p className="kicker">Trilha de estudos</p>
            <h1>Montando o caminho a partir da sua prova.</h1>
            <p>Isso usa o resultado que você já tem. Não gera de novo a cada visita.</p>
            <span className="spinner" aria-hidden="true" />
          </section>
        ) : null}

        {state === "error" ? (
          <section className="trail-empty">
            <p className="kicker">Trilha de estudos</p>
            <h1>Não deu para abrir a trilha.</h1>
            <p>{error || "Tente de novo."}</p>
            <button
              className="btn btn-primary"
              type="button"
              onClick={() => {
                setState("loading");
                void generateStudyTrail().then((payload) => {
                  if (payload.error) {
                    setError(payload.error);
                    setState("error");
                    return;
                  }
                  applyTrail(payload);
                });
              }}
            >
              Tentar novamente
            </button>
          </section>
        ) : null}

        {state === "need_exam" ? (
          <section className="trail-empty">
            <p className="kicker">Trilha de estudos</p>
            <h1>A trilha nasce da prova completa.</h1>
            <p>Termine uma avaliação. A nota por tema vira a ordem do que estudar, com material do catálogo.</p>
            <a className="btn btn-primary" href="/avaliacao">
              Começar avaliação
            </a>
          </section>
        ) : null}

        {state === "paywall" ? (
          <section className="trail-pay">
            <div className="trail-pay-copy">
              <p className="kicker">Plano Membro</p>
              <h1>A trilha completa é do Membro.</h1>
              <p>
                Ordem do que mais faltou, vídeos e leituras do catálogo, flashcards com revisão em 1, 3, 7 e 14 dias, e
                checkpoint de 70% para abrir o próximo módulo.
              </p>
              <a className="btn btn-primary" href="/planos">
                Ver plano Membro
              </a>
            </div>
            <div className="trail-blur" aria-hidden="true">
              {blurModules.map((item) => (
                <div key={item.name} className="trail-blur-row">
                  <b>{item.n}</b>
                  <span>{item.name}</span>
                  <i />
                </div>
              ))}
            </div>
          </section>
        ) : null}

        {state === "ready" && trail ? (
          <>
            <header className="trail-head">
              <p className="kicker">Trilha de estudos</p>
              <h1>{trail.message}</h1>
              <section className="trail-summary" aria-label="Resumo da trilha">
                <div className="trail-summary-top">
                  <div>
                    <p className="trail-summary-label">Temas prioritários</p>
                    <ul className="trail-pills">
                      {trail.priorities.map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  </div>
                  <p className="trail-weeks">
                    <span>Estimativa</span>
                    <strong>{trail.weeks} {trail.weeks === 1 ? "semana" : "semanas"}</strong>
                  </p>
                </div>
                <div className="trail-summary-bottom">
                  <label className="trail-hours">
                    <span>Ritmo de estudo</span>
                    <strong>{hours} h por semana</strong>
                    <input
                      type="range"
                      min={2}
                      max={20}
                      value={hours}
                      aria-label="Horas de estudo por semana"
                      onChange={(event) => setHours(Number(event.target.value))}
                      onPointerUp={(event) =>
                        void setStudyHours(Number(event.currentTarget.value)).then((payload) => payload.modules && applyTrail(payload))
                      }
                      onKeyUp={(event) =>
                        void setStudyHours(Number(event.currentTarget.value)).then((payload) => payload.modules && applyTrail(payload))
                      }
                    />
                  </label>
                  <div className="trail-progress">
                    <div className="trail-progress-copy">
                      <span>Progresso</span>
                      <strong>{trail.progress}% concluído</strong>
                    </div>
                    <div className="trail-bar" role="progressbar" aria-label="Progresso da trilha" aria-valuemin={0} aria-valuemax={100} aria-valuenow={trail.progress}>
                      <span style={{ width: `${trail.progress}%` }} />
                    </div>
                  </div>
                </div>
              </section>
            </header>

            {next ? (
              <section className="trail-today trail-next-step">
                <div>
                  <p className="exam-card-kicker">Continuar</p>
                  <h2>Próximo passo: {KIND_LABEL[next.type] || next.type}</h2>
                  <p>{next.theme || "Trilha de estudos"} · {next.duration_min} min</p>
                  <span className="trail-next-resource" title={displayResourceTitle(next.title)}>{displayResourceTitle(next.title)}</span>
                </div>
                <button className="btn btn-primary" type="button" onClick={() => void openStep(next)} disabled={busy}>
                  Continuar de onde parou
                </button>
              </section>
            ) : null}

            {trail.reviews && trail.reviews.length > 0 ? (
              <section className="trail-today exam-card">
                <p className="exam-card-kicker">Revisão de hoje</p>
                <h2>Flashcards no dia {trail.reviews[0].interval_day}.</h2>
                <ul className="trail-review-list">
                  {trail.reviews.map((item) => (
                    <li key={item.id}>
                      <span>Revisão {item.interval_day} dias</span>
                      <button className="btn btn-line" type="button" onClick={() => void finishStudyReview(item.id).then((payload) => payload.modules && applyTrail(payload))}>
                        Feito
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}

            {note ? <p className="account-toast">{note}</p> : null}

            <ol className="trail-map">
              {trail.modules.map((module, index) => module.status !== "locked" ? renderModule(module, index) : null)}
            </ol>
            {trail.modules.some((module) => module.status === "locked") ? (
              <details className="trail-locked-group">
                <summary>Próximos módulos ({trail.modules.filter((module) => module.status === "locked").length})</summary>
                <ol className="trail-map">
                  {trail.modules.map((module, index) => module.status === "locked" ? renderModule(module, index) : null)}
                </ol>
              </details>
            ) : null}
          </>
        ) : null}
      </div>

      {open && resource ? (
        <div className="result-panel" role="dialog" aria-modal="true" aria-labelledby="trail-resource-title" onClick={() => setOpen(null)}>
          <div className="path-card trail-viewer" onClick={(event) => event.stopPropagation()}>
            <p className="kicker">{KIND_LABEL[open.type] || resource.kind}</p>
            <h2 id="trail-resource-title">{displayResourceTitle(resource.title)}</h2>
            {resource.summary && resource.summary !== resource.body.split("\n")[0] ? <p>{resource.summary}</p> : null}
            {resource.kind === "video" ? (
              <section className="trail-video-script" aria-label="Roteiro da aula">
                <p className="trail-video-script-label">Roteiro da aula</p>
                <p className="trail-video-description">{resource.summary || resource.body.split("\n\n")[0]}</p>
                {videoSupplement.map((paragraph, index) => (
                  <p className="trail-video-description" key={index}>{paragraph}</p>
                ))}
                {resource.extra?.key_points?.length ? (
                  <ul className="trail-video-points">
                    {resource.extra.key_points.map((point) => <li key={point}>{point}</li>)}
                  </ul>
                ) : null}
              </section>
            ) : null}
            {resource.kind === "flashcard" && cards.length ? (
              <div className="trail-card">
                <p>
                  {flip + 1} / {cards.length}
                </p>
                <button type="button" className="trail-flip" onClick={() => setShowBack((value) => !value)}>
                  {showBack ? cards[flip].back : cards[flip].front}
                </button>
                <div className="flow-actions">
                  <button className="btn btn-line" type="button" disabled={flip === 0} onClick={() => { setFlip((n) => n - 1); setShowBack(false); }}>
                    Anterior
                  </button>
                  <button
                    className="btn btn-line"
                    type="button"
                    disabled={flip >= cards.length - 1}
                    onClick={() => {
                      setFlip((n) => n + 1);
                      setShowBack(false);
                    }}
                  >
                    Próxima
                  </button>
                </div>
              </div>
            ) : null}
            {["reading", "diagnose", "exercise", "reinforce", "project"].includes(resource.kind) ? (
              <div className="trail-read">
                {resource.body.split("\n").map((line, index) => (
                  <p key={index}>{line}</p>
                ))}
              </div>
            ) : null}
            {resource.kind === "checkpoint" ? (
              <ol className="trail-quiz">
                {questions.map((question, index) => (
                  <li key={question.prompt}>
                    <p>{question.prompt}</p>
                    {question.choices.map((choice, choiceIndex) => (
                      <label key={choice}>
                        <input
                          type="radio"
                          name={`q-${index}`}
                          checked={answers[index] === choiceIndex}
                          onChange={() => setAnswers((current) => ({ ...current, [index]: choiceIndex }))}
                        />
                        {choice}
                      </label>
                    ))}
                  </li>
                ))}
              </ol>
            ) : null}
            {note ? <p>{note}</p> : null}
            <div className="flow-actions">
              {resource.kind === "checkpoint" ? (
                <button ref={primaryActionRef} className="btn btn-primary" type="button" onClick={() => void sendCheckpoint()} disabled={busy}>
                  Enviar checkpoint
                </button>
              ) : (
                <button ref={primaryActionRef} className="btn btn-primary" type="button" onClick={() => void markDone()} disabled={busy || open.status === "done"}>
                  {open.status === "done" ? "Já feito" : "Marcar como feito"}
                </button>
              )}
              <button className="btn btn-line" type="button" onClick={() => setOpen(null)}>
                Fechar
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </main>
  );
}
