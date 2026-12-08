"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { NoCopy } from "@/components/no-copy";
import { PhaseGate } from "@/components/phase-gate";
import { userId } from "@/lib/user-id";

const TRACKS: Record<string, { label: string; lead: string }> = {
  fullstack: {
    label: "Full Stack",
    lead: "Contrato, API e o que a tela faz com a resposta. Escolha até cinco linguagens. O debug depois reparte cinco códigos entre elas.",
  },
  "ai-engineer": {
    label: "AI Engineer",
    lead: "Contexto, modelo e a decisão que sai disso. Escolha até cinco linguagens. O debug depois reparte cinco códigos entre elas.",
  },
  data: {
    label: "Data Engineer",
    lead: "Pipeline, modelo e qualidade do dado. Escolha até cinco linguagens. O debug depois reparte cinco códigos entre elas.",
  },
};

const API = "/api";
const LANGUAGES = ["Python", "JavaScript", "TypeScript", "Java", "Go", "C#", "Rust", "SQL"];
const WAIT_DAYS = 7;

type Question = { id: string; question: string; choices: string[] };

function ProvaScreen() {
  const params = useSearchParams();
  const area = params.get("trilha") || "";
  const track = TRACKS[area];
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [languages, setLanguages] = useState<string[]>([]);
  const [quizId, setQuizId] = useState("");
  const [questions, setQuestions] = useState<Question[]>([]);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [sent, setSent] = useState(false);
  const [quizIndex, setQuizIndex] = useState(0);
  const [gate, setGate] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const router = useRouter();
  const asking = useRef(false);

  useEffect(() => {
    sessionStorage.removeItem("ttp-done");
    sessionStorage.removeItem("ttp-quiz");
    sessionStorage.removeItem("ttp-area");
    sessionStorage.removeItem("ttp-step");
    sessionStorage.removeItem("ttp-debug-done");
    setLanguages([]);
    setQuizId("");
    setQuestions([]);
    setAnswers({});
    setSent(false);
    setGate(false);
    setAccepted(false);
    const onShow = (event: PageTransitionEvent) => {
      if (event.persisted) window.location.reload();
    };
    window.addEventListener("pageshow", onShow);
    return () => window.removeEventListener("pageshow", onShow);
  }, [area]);

  useEffect(() => {
    if (accepted && questions.length) setGate(false);
  }, [accepted, questions.length]);

  function toggle(language: string) {
    setLanguages((current) => {
      if (current.includes(language)) return current.filter((item) => item !== language);
      if (current.length >= 5) return current;
      return [...current, language];
    });
  }

  function openContract() {
    if (!track) {
      setStatus("Escolha a trilha antes de gerar as perguntas.");
      return;
    }
    if (!languages.length) {
      setStatus("Escolha pelo menos uma linguagem.");
      return;
    }
    setStatus("");
    setAccepted(false);
    setGate(true);
    void generateQuiz();
  }

  async function generateQuiz() {
    if (!track || !languages.length || asking.current) return;
    asking.current = true;
    setSent(false);
    try {
      const response = await fetch(`${API}/quiz`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ area, userId: userId(), languages }),
      });
      const payload = await response.json();
      if (!response.ok || payload.error) {
        setStatus(payload.error || "Não foi possível gerar o quiz.");
        asking.current = false;
        return;
      }
      setQuizId(payload.quizId);
      setQuestions(payload.questions);
      setAnswers({});
      setStatus("");
    } catch {
      setStatus("Não foi possível gerar a prova.");
      asking.current = false;
    }
  }

  function agree() {
    setAccepted(true);
  }

  useEffect(() => {
    if (!quizId) return;
    fetch("/api/debug", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quizId }),
    }).catch(() => undefined);
  }, [quizId]);

  async function gradeQuiz() {
    const missing = questions.filter((question) => !answers[question.id]).length;
    if (missing) {
      setStatus(missing === 1 ? "Falta 1 pergunta." : `Faltam ${missing} perguntas.`);
      return;
    }
    setBusy(true);
    setStatus("Enviando.");
    try {
      const response = await fetch(`${API}/quiz/grade`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          quizId,
          languages,
          userId: userId(),
          answers: questions.map((question) => ({ id: question.id, choice: answers[question.id] ?? "" })),
        }),
      });
      const payload = await response.json();
      if (payload.error) {
        setStatus(payload.error);
        return;
      }
      setSent(true);
      setStatus("Respostas registradas.");
      router.replace(`/prova/debug?quiz=${quizId}`);
    } catch {
      setStatus("Não foi possível registrar.");
    } finally {
      setBusy(false);
    }
  }

  const answered = questions.filter((question) => answers[question.id]).length;
  const onQuiz = questions.length > 0 && !gate;

  if (gate) {
    return (
      <PhaseGate
        step="Próxima fase"
        kicker={track ? track.label : "Trilha"}
        title="Como vão ser as perguntas."
        lead=""
        points={[
          `Intervalo de ${WAIT_DAYS} dias. Dependendo do plano, a próxima avaliação só começa depois desse prazo.`,
          "Quinze conceitos, uma escolha em cada. A pergunta é da trilha e das linguagens que você marcou.",
          "Não há volta para trocar a resposta depois de enviar. O envio abre a fase de código.",
        ]}
        accepted={accepted}
        pending={!questions.length}
        error={status}
        loadingText="As perguntas estão sendo montadas baseado no seu perfil."
        onAgree={agree}
      />
    );
  }

  return (
    <main className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <a
            className="logo"
            href="/home"
            onClick={(event) => {
              event.preventDefault();
              router.replace("/home");
            }}
          >
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>
          <p>{onQuiz ? "Passo 2 de 4 · Conceitos" : "Passo 1 de 4 · Linguagens"}</p>
        </div>
      </header>

      <div className={onQuiz ? "wrap sheet-wrap stage-in" : "wrap exam-grid stage-in"} key={onQuiz ? "quiz" : "langs"}>
        {!onQuiz && <div className="exam-copy">
          <p className="kicker">{track ? track.label : "Trilha"}</p>
          <h1>Escolha as linguagens do código.</h1>
          <p className="lead">
            {track
              ? track.lead
              : "Volte para a página inicial e escolha Full Stack, AI Engineer ou Data Engineer."}
          </p>
          <ol className="exam-steps">
            <li className={onQuiz ? "is-done" : "is-on"}>Linguagens do debug</li>
            <li className={onQuiz ? "is-on" : undefined}>Perguntas da trilha</li>
            <li>Cinco códigos para corrigir</li>
            <li>Mini projeto</li>
          </ol>
        </div>}

        {!onQuiz && (
          <section className="exam-card" aria-label="Linguagens">
            <p className="exam-card-kicker">Até cinco</p>
            <h2>O que entra no debug</h2>
            <p>O quiz não usa essas linguagens. Elas definem em qual idioma os cinco códigos seguintes aparecem.</p>
            <div className="lang-row">
              {LANGUAGES.map((language) => {
                const on = languages.includes(language);
                return (
                  <button
                    key={language}
                    type="button"
                    className={on ? "lang is-on" : "lang"}
                    onClick={() => toggle(language)}
                    aria-pressed={on}
                    disabled={!track || (languages.length >= 5 && !on)}
                  >
                    {language}
                  </button>
                );
              })}
            </div>
            <p className="exam-count">
              <strong>{languages.length}</strong> de 5 selecionadas
            </p>
            {track && (
              <div className="flow-actions">
                <button className="btn btn-primary" type="button" onClick={openContract} disabled={busy || !languages.length}>
                  {busy ? "Preparando as perguntas" : "Seguir para as perguntas"} <span aria-hidden="true">→</span>
                </button>
                <Link className="btn btn-line" href="/home">
                  Trocar trilha
                </Link>
              </div>
            )}
            <p className="status" role="status">
              {status}
            </p>
          </section>
        )}

        {onQuiz && questions[quizIndex] && (
          <NoCopy className="quiz-board" as="section" aria-label="Perguntas">
            <aside className="quiz-q">
              <p className="exam-card-kicker">{track?.label}</p>
              <p className="quiz-index">{String(quizIndex + 1).padStart(2, "0")}<span> / {String(questions.length).padStart(2, "0")}</span></p>
              <h1>{questions[quizIndex].question}</h1>
              <p className="quiz-note">{answered} de {questions.length} respondidas.</p>
              <div className="quiz-map" aria-label="Mapa das questões">
                {questions.map((question, index) => (
                  <button
                    key={question.id}
                    type="button"
                    className={index === quizIndex ? "is-on" : answers[question.id] ? "is-done" : "is-open"}
                    onClick={() => setQuizIndex(index)}
                  >
                    {String(index + 1).padStart(2, "0")}
                  </button>
                ))}
              </div>
            </aside>
            <div className="quiz-a">
              {questions[quizIndex].choices.map((choice, choiceIndex) => {
                const picked = answers[questions[quizIndex].id] === String(choiceIndex);
                const label = typeof choice === "string" ? choice : String((choice as { text?: string }).text || "");
                return (
                  <button
                    key={`${questions[quizIndex].id}-${choiceIndex}`}
                    type="button"
                    className={picked ? "quiz-opt is-on" : "quiz-opt"}
                    onClick={() => setAnswers((current) => ({ ...current, [questions[quizIndex].id]: String(choiceIndex) }))}
                  >
                    <span>{String.fromCharCode(65 + choiceIndex)}</span>
                    <strong>{label}</strong>
                  </button>
                );
              })}
              <div className="flow-actions">
                <button className="btn btn-line" type="button" disabled={quizIndex === 0} onClick={() => setQuizIndex((index) => Math.max(0, index - 1))}>
                  Anterior
                </button>
                {quizIndex < questions.length - 1 ? (
                  <button className="btn btn-primary" type="button" onClick={() => setQuizIndex((index) => index + 1)}>
                    Próxima <span aria-hidden="true">→</span>
                  </button>
                ) : (
                  <button className="btn btn-primary" type="button" onClick={gradeQuiz} disabled={busy || answered < questions.length}>
                    {busy ? "Enviando" : "Enviar e abrir o código"} <span aria-hidden="true">→</span>
                  </button>
                )}
              </div>
              <p className="status" role="status">{status}</p>
            </div>
          </NoCopy>
        )}
      </div>
    </main>
  );
}

export default function ProvaPage() {
  return (
    <Suspense fallback={<main className="flow" />}>
      <ProvaScreen />
    </Suspense>
  );
}
