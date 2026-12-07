"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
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
    const onShow = (event: PageTransitionEvent) => {
      if (event.persisted) window.location.reload();
    };
    window.addEventListener("pageshow", onShow);
    return () => window.removeEventListener("pageshow", onShow);
  }, [area]);

  function toggle(language: string) {
    setLanguages((current) => {
      if (current.includes(language)) return current.filter((item) => item !== language);
      if (current.length >= 5) return current;
      return [...current, language];
    });
  }

  async function generateQuiz() {
    if (!track) {
      setStatus("Escolha a trilha antes de gerar as perguntas.");
      return;
    }
    if (!languages.length) {
      setStatus("Escolha pelo menos uma linguagem.");
      return;
    }
    if (asking.current) return;
    asking.current = true;
    setBusy(true);
    setStatus("Preparando as 15 perguntas.");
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
    } finally {
      setBusy(false);
    }
  }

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
  const onQuiz = questions.length > 0;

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

      <div className="wrap exam-grid">
        <div className="exam-copy">
          <p className="kicker">{track ? track.label : "Trilha"}</p>
          <h1>{onQuiz ? "Quinze conceitos. Uma escolha em cada." : "Escolha as linguagens do código."}</h1>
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
        </div>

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
                <button className="btn btn-primary" type="button" onClick={generateQuiz} disabled={busy || !languages.length}>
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

        {onQuiz && (
          <section className="exam-card exam-card-wide" aria-label="Perguntas">
            <p className="exam-card-kicker">
              {answered} de {questions.length} respondidas
            </p>
            <div className="quiz-meter" aria-hidden="true">
              <span style={{ width: `${(answered / questions.length) * 100}%` }} />
            </div>
            <div className="quiz-list">
              {questions.map((question, index) => (
                <fieldset className="quiz-card" key={question.id}>
                  <legend>
                    <span>{String(index + 1).padStart(2, "0")}</span>
                    {question.question}
                  </legend>
                  {question.choices.map((choice, choiceIndex) => (
                    <label className="opt" key={choice}>
                      <input
                        type="radio"
                        name={question.id}
                        checked={answers[question.id] === String(choiceIndex)}
                        onChange={() => setAnswers((current) => ({ ...current, [question.id]: String(choiceIndex) }))}
                      />
                      <span>{choice}</span>
                    </label>
                  ))}
                </fieldset>
              ))}
            </div>
            {!sent && (
              <div className="flow-actions">
                <button className="btn btn-primary" type="button" onClick={gradeQuiz} disabled={busy}>
                  {busy ? "Enviando" : "Enviar e abrir o código"} <span aria-hidden="true">→</span>
                </button>
              </div>
            )}
            <p className="status" role="status">
              {status}
            </p>
          </section>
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
