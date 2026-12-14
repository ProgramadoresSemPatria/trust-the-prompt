"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { NoCopy } from "@/components/no-copy";
import { PhaseGate } from "@/components/phase-gate";
import { KycGateNotice } from "@/components/kyc/kyc-gate-notice";
import { useKycStart } from "@/components/kyc/use-kyc-start";
import { currentAssessment, enterExamPhase, fetchGenerationStatus, gradeQuiz as postGrade, listAssessments, progress, saveDraft, startQuiz } from "@/lib/api";
import { AccountBar } from "@/components/account-bar";
import { accessToken, currentUser, loginUrl } from "@/lib/auth";
import { clearExam, examPath, loadExam, normalizeTrack, rememberExam, sameTrack, saveExam } from "@/lib/exam-session";

const TRACKS: Record<string, { label: string; lead: string }> = {
  fullstack: {
    label: "Full Stack",
    lead: "Contrato, API e o que a tela faz com a resposta. Escolha até cinco linguagens. O debug depois reparte dois códigos entre elas.",
  },
  "ai-engineer": {
    label: "AI Engineer",
    lead: "Contexto, modelo e a decisão que sai disso. Escolha até cinco linguagens. O debug depois reparte dois códigos entre elas.",
  },
  data: {
    label: "Data Engineer",
    lead: "Pipeline, modelo e qualidade do dado. Escolha até cinco linguagens. O debug depois reparte dois códigos entre elas.",
  },
};

const LANGUAGES = ["Python", "JavaScript", "TypeScript", "Java", "Go", "C#", "Rust", "SQL"];
const WAIT_DAYS = 30;
const QUIZ_QUESTION_COUNT = 5;

type Question = { id: string; question: string; choices: string[]; slot?: number };

function mergeQuizStreamItems(
  collected: Question[],
  batch: Array<{ slot?: number; content?: unknown }>,
): Question[] {
  const bySlot = new Map<number, Question>();
  collected.forEach((item, index) => {
    const parsedId = Number(item.id);
    const slot = Number.isInteger(item.slot) ? item.slot! : Number.isInteger(parsedId) && parsedId > 0 ? parsedId - 1 : index;
    bySlot.set(slot, { ...item, slot, id: String(slot + 1) });
  });
  for (const row of batch) {
    const raw = row.content;
    if (!raw || typeof raw !== "object") continue;
    const content = raw as { id?: string; question?: string; choices?: unknown };
    if (typeof content.question === "string" && content.question) {
      const slot = typeof row.slot === "number" ? row.slot : Number(content.id) - 1;
      if (!Number.isInteger(slot) || slot < 0) continue;
      bySlot.set(slot, {
        id: String(slot + 1),
        question: content.question,
        choices: Array.isArray(content.choices) ? content.choices.map(String) : [],
        slot,
      });
    }
  }
  return Array.from(bySlot.entries()).sort(([slotA], [slotB]) => slotA - slotB).map(([, item]) => item);
}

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
  const [otherOpen, setOtherOpen] = useState<{ quizId: string; area: string; phase: string; label: string } | null>(null);
  const [kycGate, setKycGate] = useState(false);
  const kycStart = useKycStart();
  const router = useRouter();
  const asking = useRef(false);

  function blockOtherTrack(openArea: string, quizId: string, phase: string) {
    const normalized = normalizeTrack(openArea);
    const label = TRACKS[normalized]?.label || normalized;
    setOtherOpen({ quizId, area: normalized, phase: phase || "quiz", label });
    setStatus(`Você já tem a trilha ${label} em andamento. Só é possível fazer uma prova por vez.`);
    setLanguages([]);
    setQuizId("");
    setQuestions([]);
    setAnswers({});
    setSent(false);
    setGate(false);
    setAccepted(false);
  }

  useEffect(() => {
    if (!accessToken()) {
      window.location.href = loginUrl(`/prova?trilha=${area}`);
      return;
    }
    const stored = loadExam();
    const resume = (payload: { quizId?: string; token?: string; area?: string; phase?: string; questions?: Question[]; answers?: Record<string, string>; languages?: string[]; error?: string }) => {
      if (payload?.error || !payload.quizId || !payload.questions?.length) return;
      rememberExam(payload.quizId, payload.token, payload.area || area);
      if (payload.phase && payload.phase !== "quiz") {
        router.replace(examPath(payload.phase, payload.quizId, payload.area || area));
        return;
      }
      setQuizId(payload.quizId);
      setQuestions(payload.questions);
      setAnswers(payload.answers || {});
      setLanguages(payload.languages || languages);
      setAccepted(true);
      setGate(false);
      setOtherOpen(null);
    };
    void (async () => {
      const open = await currentAssessment().catch(() => null);
      if (open?.quizId && open.area && !sameTrack(open.area, area)) {
        if (stored?.quizId && !sameTrack(stored.area, area)) clearExam();
        blockOtherTrack(open.area, open.quizId, open.phase || "quiz");
        return;
      }
      if (open?.quizId && sameTrack(open.area || area, area)) {
        resume(open);
        return;
      }
      if (stored?.quizId && stored.area && !sameTrack(stored.area, area)) {
        clearExam();
      }
      if (stored?.quizId && sameTrack(stored.area, area)) {
        const payload = await progress(stored.quizId).catch(() => null);
        if (!payload) return;
        if (payload?.phase === "score" || payload?.phase === "done") {
          const listed = await listAssessments();
          const until = listed?.locks?.[area] || listed?.locks?.[payload.area];
          if (until) {
            router.replace(`/prova/espera?trilha=${encodeURIComponent(area)}&ate=${encodeURIComponent(until)}`);
            return;
          }
        }
        resume(payload);
        return;
      }
      setOtherOpen(null);
      setLanguages([]);
      setQuizId("");
      setQuestions([]);
      setAnswers({});
      setSent(false);
      setGate(false);
      setAccepted(false);
    })();
  }, [area]);

  useEffect(() => {
    if (accepted && questions.length) setGate(false);
  }, [accepted, questions.length]);

  useEffect(() => {
    if (!quizId || questions.length >= QUIZ_QUESTION_COUNT) return;
    let cancelled = false;
    void (async () => {
      for (let round = 0; round < 40 && !cancelled; round += 1) {
        // Fetch the full ready snapshot each time. A slot cursor can skip a late
        // item when parallel generation completes slots out of order.
        const gen = await fetchGenerationStatus(quizId, { phase: "quiz", after: -1 }).catch(() => null);
        const stream = gen?.generation?.stream;
        const batch = stream?.items || [];
        const mergedCount = mergeQuizStreamItems(questions, batch).length;
        if (batch.length) {
          setQuestions((prev) => {
            const merged = mergeQuizStreamItems(prev, batch);
            return merged.slice(0, QUIZ_QUESTION_COUNT);
          });
        }
        const expected = stream?.expectedTotal ?? QUIZ_QUESTION_COUNT;
        const ready = stream?.readyCount ?? 0;
        const terminal = Boolean(stream?.terminal) || stream?.status === "done" || stream?.status === "failed";
        if (mergedCount >= expected) {
          setStatus("");
          return;
        }
        if (terminal && ready < expected) {
          setStatus(`A geração terminou com ${ready} de ${expected} perguntas. Tentando recuperar as que faltam…`);
        } else if (ready >= expected) {
          setStatus(`O servidor concluiu ${ready} perguntas; sincronizando a lista (${mergedCount} de ${expected})…`);
        }
        await new Promise((resolve) => window.setTimeout(resolve, ready >= expected ? 500 : Math.min(1200 + round * 300, 3200)));
      }
      if (!cancelled) {
        const latest = await fetchGenerationStatus(quizId, { phase: "quiz", after: -1 }).catch(() => null);
        const stream = latest?.generation?.stream;
        const ready = Number(stream?.readyCount || 0);
        const expected = Number(stream?.expectedTotal || QUIZ_QUESTION_COUNT);
        if (ready < expected) {
          setStatus(`Ainda faltam perguntas do quiz (${ready} de ${expected}). Tente atualizar a tela em instantes.`);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [quizId, questions.length]);

  function toggle(language: string) {
    setLanguages((current) => {
      if (current.includes(language)) return current.filter((item) => item !== language);
      if (current.length >= 5) return current;
      return [...current, language];
    });
  }

  function openContract() {
    if (otherOpen) {
      setStatus(`Termine ou abandone a trilha ${otherOpen.label} antes de iniciar outra.`);
      return;
    }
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
      const payload = await startQuiz(area, languages);
      if (payload.retry_at) {
        asking.current = false;
        router.replace(`/prova/espera?trilha=${encodeURIComponent(area)}&ate=${encodeURIComponent(payload.retry_at)}`);
        return;
      }
      if (payload.error) {
        if (payload.code === "kyc_required") {
          setKycGate(true);
          setStatus("");
          asking.current = false;
          setGate(false);
          return;
        }
        const openTrack = String(payload.track || payload.area || "");
        if (payload.quizId && openTrack && !sameTrack(openTrack, area)) {
          blockOtherTrack(openTrack, String(payload.quizId), "quiz");
          asking.current = false;
          setGate(false);
          return;
        }
        if (payload.quizId && payload.error) {
          rememberExam(payload.quizId, payload.token, openTrack || area);
          const state = await progress(payload.quizId);
          asking.current = false;
          if (!state.error) {
            router.replace(examPath(state.phase || "quiz", payload.quizId, openTrack || area));
            return;
          }
        }
        setStatus(payload.error || "Não foi possível gerar o quiz.");
        asking.current = false;
        setGate(false);
        return;
      }
      saveExam({ quizId: payload.quizId, token: payload.token, area });
      setQuizId(payload.quizId);
      let collected = Array.isArray(payload.questions) ? [...payload.questions] : [];
      if (payload.status !== "generating" && Array.isArray(payload.questions) && payload.questions.length) {
        collected = payload.questions;
      }
      setQuestions(mergeQuizStreamItems([], collected).slice(0, QUIZ_QUESTION_COUNT));
      setAnswers({});
      setStatus("");
      asking.current = false;
    } catch {
      setStatus("Não foi possível gerar a prova.");
      asking.current = false;
    }
  }

  function agree() {
    setAccepted(true);
    if (quizId) void enterExamPhase("quiz", quizId).catch(() => undefined);
  }

  async function startKycFromGate() {
    const result = await kycStart.startIdentityVerification();
    if (result === "already_verified") {
      setKycGate(false);
      setStatus("Sua identidade já está verificada. Tente iniciar a avaliação novamente.");
    }
  }

  async function gradeQuiz() {
    if (questions.length < QUIZ_QUESTION_COUNT) {
      setStatus(`Aguarde as ${QUIZ_QUESTION_COUNT} perguntas do quiz. ${questions.length} de ${QUIZ_QUESTION_COUNT} chegaram até agora.`);
      return;
    }
    const missing = questions.filter((question) => !answers[question.id]).length;
    if (missing) {
      setStatus(missing === 1 ? "Falta 1 pergunta." : `Faltam ${missing} perguntas.`);
      return;
    }
    setBusy(true);
    setStatus("Enviando.");
    try {
      const payload = await postGrade({
        quizId,
        languages,
        answers: questions.map((question) => ({ id: question.id, choice: answers[question.id] ?? "" })),
      });
      if (payload.error) {
        setStatus(payload.error || "Não foi possível registrar.");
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
  const quizComplete = questions.length === QUIZ_QUESTION_COUNT && answered === QUIZ_QUESTION_COUNT;
  const onQuiz = questions.length > 0 && !gate;

  if (gate) {
    return (
      <PhaseGate
        step="Próxima fase"
        kicker={track ? track.label : "Trilha"}
        title="Como vão ser as perguntas."
        lead=""
        points={[
          `No Free a mesma trilha espera ${currentUser()?.wait_days || WAIT_DAYS} dias. No Membro, 10 dias. A trilha de estudos depois da nota é do Membro.`,
          "Cinco conceitos, uma escolha em cada. A pergunta é da trilha e das linguagens que você marcou.",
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
          <div className="exam-bar-meta">
            <p>{onQuiz ? "Passo 2 de 4 · Conceitos" : "Passo 1 de 4 · Linguagens"}</p>
            <AccountBar compact />
          </div>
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
            <li>Dois códigos para corrigir</li>
            <li>Mini projeto</li>
          </ol>
        </div>}

        {!onQuiz && otherOpen && (
          <section className="exam-card" aria-label="Prova em andamento">
            <p className="exam-card-kicker">Uma prova por vez</p>
            <h2>Você já está em {otherOpen.label}</h2>
            <p>Conclua essa trilha ou abandone a tentativa na conta antes de abrir outra.</p>
            <div className="flow-actions">
              <a className="btn btn-primary exam-open-assessment" href={examPath(otherOpen.phase, otherOpen.quizId, otherOpen.area)}>
                Continuar {otherOpen.label} <span aria-hidden="true">→</span>
              </a>
              <Link className="btn btn-line" href="/conta#avaliacao-em-andamento">
                Abrir conta
              </Link>
            </div>
            {status ? <p className="status" role="status">{status}</p> : null}
          </section>
        )}

        {!onQuiz && !otherOpen && kycGate && (
          <KycGateNotice
            starting={kycStart.starting}
            feedback={kycStart.feedback}
            onStart={() => void startKycFromGate()}
          />
        )}

        {!onQuiz && !otherOpen && !kycGate && (
          <section className="exam-card" aria-label="Linguagens">
            <p className="exam-card-kicker">Até cinco</p>
            <h2>O que entra no debug</h2>
            <p>O quiz não usa essas linguagens. Elas definem em qual idioma os dois códigos seguintes aparecem.</p>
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
              <p className="quiz-index">{String(quizIndex + 1).padStart(2, "0")}<span> / {String(QUIZ_QUESTION_COUNT).padStart(2, "0")}</span></p>
              <h1>{questions[quizIndex].question}</h1>
              <p className="quiz-note">{answered} de {QUIZ_QUESTION_COUNT} respondidas · {questions.length} de {QUIZ_QUESTION_COUNT} perguntas prontas.</p>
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
                    onClick={() => {
                      const next = { ...answers, [questions[quizIndex].id]: String(choiceIndex) };
                      setAnswers(next);
                      void saveDraft("quiz", {
                        answers: questions.map((question) => ({ id: question.id, choice: next[question.id] ?? "" })),
                      });
                    }}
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
                  <button className="btn btn-primary" type="button" onClick={gradeQuiz} disabled={busy || !quizComplete}>
                    {busy ? "Enviando" : questions.length < QUIZ_QUESTION_COUNT ? "Aguardando perguntas" : "Enviar e abrir o código"} <span aria-hidden="true">→</span>
                  </button>
                )}
              </div>
              <p className="status" role="status">{status || (questions.length < QUIZ_QUESTION_COUNT ? `Aguardando a geração: ${questions.length} de ${QUIZ_QUESTION_COUNT} perguntas prontas.` : "")}</p>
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
