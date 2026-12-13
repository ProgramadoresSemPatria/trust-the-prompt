"use client";

import { useEffect, useMemo, useState } from "react";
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
  extra?: { cards?: { front: string; back: string }[]; questions?: { prompt: string; choices: string[] }[] };
};

const KIND_LABEL: Record<string, string> = {
  diagnose: "Diagnóstico",
  concept: "Vídeo",
  reading: "Leitura",
  flashcards: "Flashcards",
  practice: "Prática",
  checkpoint: "Checkpoint",
  reinforce: "Reforço",
  project: "Desafio",
  video: "Vídeo",
};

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

  function applyTrail(payload: Trail) {
    setTrail(payload);
    setHours(payload.weekly_hours || 5);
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

  async function openStep(step: Step) {
    if (step.locked) return;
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
  const next = trail?.next;
  const blurModules = useMemo(
    () => ["Arquitetura", "Testes", "API e contrato", "Segurança", "Performance"].map((name, index) => ({ name, n: index + 1 })),
    [],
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
            <a href="/ranking">Ranking</a>
            <a href="/trilha" aria-current="page">
              Trilhas
            </a>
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
              <ul className="trail-pills">
                {trail.strengths.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
              <p className="trail-meta">
                Prioridade: {trail.priorities.join(" · ") || "revisão"} · {trail.weeks}{" "}
                {trail.weeks === 1 ? "semana" : "semanas"} ·{" "}
                <label>
                  {hours} h / semana
                  <input
                    type="range"
                    min={2}
                    max={20}
                    value={hours}
                    onChange={(event) => setHours(Number(event.target.value))}
                    onPointerUp={(event) =>
                      void setStudyHours(Number(event.currentTarget.value)).then((payload) => payload.modules && applyTrail(payload))
                    }
                    onKeyUp={(event) =>
                      void setStudyHours(Number(event.currentTarget.value)).then((payload) => payload.modules && applyTrail(payload))
                    }
                  />
                </label>
              </p>
              <div className="trail-bar" aria-label="Progresso">
                <span style={{ width: `${trail.progress}%` }} />
              </div>
              <p className="trail-pct">{trail.progress}% concluído</p>
            </header>

            {next ? (
              <section className="trail-today exam-card">
                <p className="exam-card-kicker">Continuar</p>
                <h2>
                  {KIND_LABEL[next.type] || next.type} · {next.theme || next.title}
                </h2>
                <p>{next.title}</p>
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
              {trail.modules.map((module, index) => (
                <li key={module.id} className={`trail-mod is-${module.status}`}>
                  <header>
                    <span>{String(index + 1).padStart(2, "0")}</span>
                    <div>
                      <strong>{module.theme}</strong>
                      <p>
                        {module.goal} · {statusOf(module.status)}
                        {module.kind === "review" ? " · opcional" : ""}
                        {module.confidence === "baixa" ? " · poucas questões na prova" : ""}
                      </p>
                    </div>
                  </header>
                  <ul>
                    {module.steps.map((step) => (
                      <li key={step.id}>
                        <button type="button" className={step.status === "done" ? "is-done" : undefined} disabled={step.locked || module.status === "locked"} onClick={() => void openStep(step)}>
                          <b>{KIND_LABEL[step.type] || step.type}</b>
                          <span>
                            {step.duration_min} min · {step.status === "done" ? "feito" : step.locked || module.status === "locked" ? "bloqueado" : "abrir"}
                            {step.score != null ? ` · ${Math.round(step.score)}%` : ""}
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </li>
              ))}
            </ol>
          </>
        ) : null}
      </div>

      {open && resource ? (
        <div className="result-panel" role="dialog" onClick={() => setOpen(null)}>
          <div className="path-card trail-viewer" onClick={(event) => event.stopPropagation()}>
            <p className="kicker">{KIND_LABEL[open.type] || resource.kind}</p>
            <h2>{resource.title}</h2>
            {resource.summary && resource.summary !== resource.body.split("\n")[0] ? <p>{resource.summary}</p> : null}
            {resource.kind === "video" ? (
              <div className="trail-player">
                <span>Vídeo do catálogo</span>
                <p>{resource.body}</p>
              </div>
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
                <button className="btn btn-primary" type="button" onClick={() => void sendCheckpoint()} disabled={busy}>
                  Enviar checkpoint
                </button>
              ) : (
                <button className="btn btn-primary" type="button" onClick={() => void markDone()} disabled={busy || open.status === "done"}>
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
