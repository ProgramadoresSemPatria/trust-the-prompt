"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { PhaseGate } from "@/components/phase-gate";
import { fetchGenerationStatus, fetchMe, issueCertificate, loadScore, progress } from "@/lib/api";
import { accessToken, currentUser, loginUrl, saveProfile } from "@/lib/auth";
import { examPath, rememberExam } from "@/lib/exam-session";
import { formatWhen, TRACK_LABEL } from "@/components/account/account-format";
import Link from "next/link";

type Area = { name: string; score: number };
type QuizReviewItem = {
  id: string;
  characteristic?: string;
  question: string;
  choices: string[];
  picked: number | null;
  correct: number;
  isCorrect: boolean;
};
type StageJustification = { nota: number; justificativa: string };
type StageReview = { score: number; justification: string; partial?: boolean };
type Score = {
  areas?: Area[];
  average?: number;
  level?: string;
  partial?: boolean;
  stage_reviews?: Record<string, StageReview>;
  validation_confidence?: { level: string; reasons: string[] };
  strengths?: string[];
  weaknesses?: string[];
  next?: string;
  message?: string;
  quizReview?: QuizReviewItem[];
  quizSummary?: { correct: number; total: number };
  justificativa_notas?: {
    debug: StageJustification;
    defesa: StageJustification;
    lab: StageJustification;
  };
};

type CertificateSummary = {
  track?: string | null;
  level?: string | null;
  issued_at?: string | null;
  validation_confidence?: { level?: string | null } | null;
};

const CHOICE_MARKS = ["A", "B", "C", "D"];

const STAGE_LABELS: Record<"debug" | "defesa" | "lab", string> = {
  debug: "Debug",
  defesa: "Defesa",
  lab: "Laboratório",
};

function StageJustificationsSection({
  blocks,
}: {
  blocks: NonNullable<Score["justificativa_notas"]>;
}) {
  const order: Array<keyof typeof STAGE_LABELS> = ["debug", "defesa", "lab"];
  return (
    <section className="stage-justifications" aria-labelledby="stage-justifications-title">
      <header className="stage-justifications-head">
        <h2 id="stage-justifications-title">Justificativa das notas</h2>
        <p>O avaliador explica o que observou em cada etapa e como isso se reflete na nota.</p>
      </header>
      <ul className="stage-justifications-grid">
        {order.map((key) => {
          const item = blocks[key];
          if (!item) return null;
          return (
            <li key={key}>
              <p className="stage-justifications-meta">
                <span>{STAGE_LABELS[key]}</span>
                <strong>{item.nota}</strong>
              </p>
              <p className="bubble">{item.justificativa}</p>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function QuizReviewSection({ items, summary }: { items: QuizReviewItem[]; summary?: { correct: number; total: number } }) {
  if (!items.length) return null;
  const correct = summary?.correct ?? items.filter((item) => item.isCorrect).length;
  const total = summary?.total ?? items.length;
  return (
    <section className="quiz-review" aria-labelledby="quiz-review-title">
      <header className="quiz-review-head">
        <h2 id="quiz-review-title">Quiz · gabarito</h2>
        <p>
          Você acertou <strong>{correct}</strong> de <strong>{total}</strong>. A alternativa correta aparece em verde; a sua escolha, quando errada, em vermelho.
        </p>
      </header>
      <ol className="quiz-review-list">
        {items.map((item, index) => (
          <li key={item.id} className={item.isCorrect ? "is-ok" : "is-miss"}>
            <p className="quiz-review-meta">
              <span>{String(index + 1).padStart(2, "0")}</span>
              {item.characteristic ? <span>{item.characteristic}</span> : null}
              <span>{item.isCorrect ? "Acertou" : "Errou"}</span>
            </p>
            <p className="quiz-review-question">{item.question}</p>
            <ul>
              {item.choices.map((choice, choiceIndex) => {
                const isCorrect = choiceIndex === item.correct;
                const isPicked = item.picked === choiceIndex;
                let className = "";
                if (isCorrect) className = "is-correct";
                else if (isPicked) className = "is-picked";
                return (
                  <li key={`${item.id}-${choiceIndex}`} className={className}>
                    <span className="quiz-review-mark">{CHOICE_MARKS[choiceIndex] || "?"}</span>
                    <span>{choice}</span>
                  </li>
                );
              })}
            </ul>
          </li>
        ))}
      </ol>
    </section>
  );
}

const MARKET: Record<string, number> = {
  Arquitetura: 54,
  "Uso de IA": 58,
  "Conhecimento geral": 56,
  "Modelagem de dados": 52,
  "API e contrato": 57,
  "Tratamento de erro": 51,
  Testes: 50,
  "Código e legibilidade": 59,
  Depuração: 55,
  "Terminal e execução": 53,
  Segurança: 50,
  Performance: 52,
  "Comunicação técnica": 56,
};

const LEVELS = [
  { name: "Iniciante", color: "#c4b48a", base: 8 },
  { name: "Júnior", color: "#3ddc6a", base: 34 },
  { name: "Pleno", color: "#7eb6ff", base: 70 },
  { name: "Sênior", color: "#f0a36b", base: 90 },
  { name: "Tech lead", color: "#F2E9D0", base: 97 },
];

function levelAt(base: number, index: number) {
  const wave = [0, -6, 4, -3, 7, -5, 2, 6, -4, 3, -2, 5, 1];
  return Math.max(0, Math.min(100, base + wave[index % wave.length]));
}

function fallbackMessage(average: number) {
  if (average <= 10) return "Você sentou e terminou. Pouca gente faz isso. O começo dói, mas você não saiu. Isso já é coragem.";
  if (average <= 55) return "Tem alguém do outro lado da tela que não largou. Isso vale. O resto se constrói em cima de quem ficou.";
  if (average <= 85) return "Você já tem chão. Não trata isso como teto. O que veio até aqui prova que dá para ir mais longe.";
  if (average <= 95) return "Olha o que você fez. Isso não é sorte. É trabalho. Segura esse orgulho e continua.";
  return "Isso é raro. Você puxou o nível e ainda chegou inteiro. Parabéns. O time precisa de gente assim.";
}

const PT_STRENGTHS = [
  "Você não desistiu. Levou a prova até o fim.",
  "Ficou na cadeira quando o pedido mudou.",
  "Respondeu a defesa em vez de abandonar.",
  "Abriu cada fase até o resultado.",
  "Persistência: isso já é um ponto.",
  "Presença: você estava aqui o tempo inteiro.",
  "Entregou código nas fases de debug e laboratório.",
  "Completou as perguntas da defesa.",
];

function looksEnglish(text: string) {
  const hits = ((text || "").match(/\b(your|you|the|this|that|with|from|only|shows|delivered|handled|raised|compared|executed|argued|completed|zero|evidence|terminal|limited|defense|security|handling|persistence|shines|through|every|section|effort|commitment|keep|fire|burning|bright|cleaner|comprehension|debug|empty|source|refusal|after|plan|change|missing|quantity|outputs|examples|multiple|tasks|functional|chat|turns|reducing|opportunities|iterative|improvement|just|lines|execution|repetitive|without|deeper|technical|justification|characters|showing|minimal|scope|implemented|despite|added|late|rather|than|initial|design|real|focus|expanding|coverage|across|all|themes|future|attempts)\b/gi) || []).length;
  const portuguese = /[ãõáéíóúçÃÕÁÉÍÓÚÇ]|você|não|para |com |que |uma |isso|ficou|prova|desist/i.test(text || "");
  return hits >= 5 || (hits >= 2 && !portuguese);
}

function inPortuguese(items: string[] | undefined, fallback: string[]) {
  const kept = (items || []).filter((item) => item && !looksEnglish(item));
  if (kept.length >= 4) return kept;
  return [...kept, ...fallback].slice(0, 8);
}

const SHORT: Record<string, string> = {
  Arquitetura: "Arq",
  "Uso de IA": "IA",
  "Conhecimento geral": "Ger",
  "Modelagem de dados": "Dad",
  "API e contrato": "API",
  "Tratamento de erro": "Err",
  Testes: "Tes",
  "Código e legibilidade": "Cód",
  Depuração: "Dbg",
  "Terminal e execução": "Ter",
  Segurança: "Seg",
  Performance: "Prf",
  "Comunicação técnica": "Com",
};

function BarChart({ areas }: { areas: Area[] }) {
  const [picked, setPicked] = useState<number | null>(null);
  const width = 560;
  const height = 268;
  const left = 32;
  const top = 18;
  const bottom = 28;
  const plotW = width - left - 12;
  const plotH = height - top - bottom;
  const group = plotW / areas.length;
  const y = (value: number) => top + plotH - (value / 100) * plotH;
  const active = picked === null ? null : areas[picked];
  const market = active ? MARKET[active.name] ?? 55 : 0;
  return (
    <div className="chart-live">
      <svg viewBox={`0 0 ${width} ${height}`} role="img">
        {[0, 25, 50, 75, 100].map((mark) => (
          <g key={mark}>
            <line x1={left} x2={width - 8} y1={y(mark)} y2={y(mark)} stroke="rgba(242,233,208,0.1)" />
            <text x={4} y={y(mark) + 4} fill="#8d8678" fontSize="10">{mark}</text>
          </g>
        ))}
        {areas.map((area, index) => {
          const avg = MARKET[area.name] ?? 55;
          const x = left + index * group;
          const bar = Math.max(group * 0.28, 6);
          const youH = Math.max((area.score / 100) * plotH, 3);
          const avgH = Math.max((avg / 100) * plotH, 3);
          const on = picked === index;
          return (
            <g
              key={area.name}
              className={on ? "is-on" : picked === null ? "" : "is-dim"}
              onClick={() => setPicked(picked === index ? null : index)}
            >
              <rect x={x} y={top} width={group} height={plotH} fill={on ? "rgba(242,233,208,0.08)" : "transparent"} rx="6" />
              <rect x={x + group * 0.18} y={top + plotH - youH} width={bar} height={youH} fill="#3ddc6a" rx="4" />
              <rect x={x + group * 0.52} y={top + plotH - avgH} width={bar} height={avgH} fill="#7eb6ff" rx="4" />
              <text x={x + group * 0.5} y={height - 8} fill={on ? "#F2E9D0" : "#8d8678"} fontSize="10" textAnchor="middle">
                {SHORT[area.name] || area.name.slice(0, 3)}
              </text>
            </g>
          );
        })}
      </svg>
      <p className="chart-tip">
        {active
          ? <><strong>{active.name}</strong>Você {active.score} · média {market} · {active.score - market >= 0 ? `+${active.score - market}` : active.score - market}</>
          : <>Clique numa barra para ver o nome completo do tema.</>}
      </p>
    </div>
  );
}

function LevelLines({ areas, you, level }: { areas: Area[]; you: number; level: string }) {
  const [focus, setFocus] = useState(level);
  const [hover, setHover] = useState<number | null>(null);
  const width = 560;
  const height = 300;
  const left = 36;
  const right = 86;
  const top = 44;
  const bottom = 18;
  const plotW = width - left - right;
  const plotH = height - top - bottom;
  const step = areas.length > 1 ? plotW / (areas.length - 1) : plotW;
  const y = (value: number) => top + plotH - (value / 100) * plotH;
  const bands = [
    { name: "Iniciante", from: 0, to: 10, color: "rgba(196,180,138,0.18)" },
    { name: "Júnior", from: 10, to: 55, color: "rgba(61,220,106,0.12)" },
    { name: "Pleno", from: 55, to: 85, color: "rgba(126,182,255,0.12)" },
    { name: "Sênior", from: 85, to: 95, color: "rgba(240,163,107,0.16)" },
    { name: "Tech lead", from: 95, to: 100, color: "rgba(242,233,208,0.12)" },
  ];
  const chosen = LEVELS.find((item) => item.name === focus) || LEVELS[1];
  const theme = hover === null ? null : areas[hover];
  const youLine = areas.map((area, index) => `${left + index * step},${y(area.score)}`).join(" ");
  const jobLine = areas.map((_, index) => `${left + index * step},${y(levelAt(chosen.base, index))}`).join(" ");
  return (
    <div className="chart-live">
      <div className="level-picks">
        {LEVELS.map((item) => (
          <button
            key={item.name}
            type="button"
            className={focus === item.name ? "is-on" : ""}
            style={{ ["--tone" as string]: item.color }}
            onClick={() => setFocus(item.name)}
          >
            {item.name}
          </button>
        ))}
      </div>
      <svg viewBox={`0 0 ${width} ${height}`} role="img">
        {bands.map((band) => (
          <g key={band.name}>
            <rect x={left} y={y(band.to)} width={plotW} height={Math.max(y(band.from) - y(band.to), 1)} fill={band.color} opacity={band.name === focus ? 1 : 0.35} />
            <text x={width - 8} y={y((band.from + band.to) / 2) + 3} fill="#8d8678" fontSize="9" textAnchor="end">{band.name}</text>
          </g>
        ))}
        <polyline points={jobLine} fill="none" stroke={chosen.color} strokeWidth="2.4" strokeDasharray="5 4" />
        <polyline points={youLine} fill="none" stroke="#3ddc6a" strokeWidth="3.4" />
        {areas.map((area, index) => {
          const px = left + index * step;
          const py = y(area.score);
          const up = area.score <= 70;
          const labelY = up ? py - (18 + (index % 2) * 14) : py + (20 + (index % 2) * 14);
          const tipY = up ? py - 6 : py + 6;
          return (
            <g key={area.name} onMouseEnter={() => setHover(index)} onMouseLeave={() => setHover(null)}>
              <line x1={px} y1={tipY} x2={px} y2={labelY + (up ? 4 : -4)} stroke="rgba(242,233,208,0.45)" />
              <polygon
                points={up ? `${px},${tipY} ${px - 3},${tipY - 5} ${px + 3},${tipY - 5}` : `${px},${tipY} ${px - 3},${tipY + 5} ${px + 3},${tipY + 5}`}
                fill="rgba(242,233,208,0.7)"
              />
              <circle cx={px} cy={py} r={hover === index ? 6 : 3.5} fill="#3ddc6a" stroke="#0c110f" strokeWidth="1" />
              <text x={px} y={labelY} fill={hover === index ? "#F2E9D0" : "#8d8678"} fontSize="9" textAnchor="middle">
                {SHORT[area.name] || area.name.slice(0, 3)}
              </text>
              <circle cx={px} cy={py} r="12" fill="transparent" />
            </g>
          );
        })}
        <line x1={left} x2={left + plotW} y1={y(you)} y2={y(you)} stroke="#3ddc6a" strokeDasharray="3 5" opacity="0.35" />
      </svg>
      <p className="chart-tip">
        {theme
          ? <><strong>{theme.name}</strong>Você {theme.score} · {focus} {levelAt(chosen.base, hover || 0)}</>
          : <>Verde sólido: você. Linha tracejada: {focus}. As faixas no fundo são os cargos.</>}
      </p>
    </div>
  );
}

function Resultado() {
  const quizId = useSearchParams().get("quiz") || "";
  const [score, setScore] = useState<Score | null>(null);
  const [status, setStatus] = useState("");
  const [panel, setPanel] = useState<"cert" | "path" | "locked" | "">("");
  const [making, setMaking] = useState(false);
  const [resultsAccepted, setResultsAccepted] = useState(false);
  const [certId, setCertId] = useState("");
  const [certificateSummary, setCertificateSummary] = useState<CertificateSummary | null>(null);
  const [issuingCertificate, setIssuingCertificate] = useState(false);
  const [certificateIssueError, setCertificateIssueError] = useState("");
  const issuingCertificateRef = useRef(false);
  const certificatePrimaryActionRef = useRef<HTMLAnchorElement | HTMLButtonElement>(null);
  const [hasPath, setHasPath] = useState(Boolean(currentUser()?.has_study_path));

  useEffect(() => {
    if (panel !== "cert") return;
    const frame = window.requestAnimationFrame(() => certificatePrimaryActionRef.current?.focus());
    return () => window.cancelAnimationFrame(frame);
  }, [panel, certId]);

  useEffect(() => {
    if (!panel) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        setPanel("");
      }
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [panel]);

  useEffect(() => {
    if (!accessToken()) {
      window.location.href = loginUrl(`/prova/resultado?quiz=${quizId}`);
      return;
    }
    if (!quizId) return;
    fetchMe().then((payload) => {
      if (payload.error) return;
      saveProfile(payload);
      setHasPath(Boolean(payload.has_study_path));
    });
    progress(quizId).then((state) => {
      if (state?.token) rememberExam(quizId, state.token, state.area);
      if (state?.phase && state.phase !== "score" && state.phase !== "done") {
        window.location.replace(examPath(state.phase, quizId, state.area));
        return;
      }
      return loadScore({ quizId });
    }).then((payload) => {
      if (payload?.areas) setScore(payload);
    }).catch(() => undefined);
  }, [quizId]);

  useEffect(() => {
    if (!quizId || score || !resultsAccepted) return;
    void generate();
  }, [quizId, score, resultsAccepted]);

  async function waitConsolidationPipeline(id: string) {
    const POLL_ATTEMPTS = 20;
    const POLL_DELAY_MS = 1500;
    let pendingChecks = 0;
    for (let attempt = 0; attempt < POLL_ATTEMPTS; attempt += 1) {
      const gen = await fetchGenerationStatus(id).catch(() => null);
      const pipeline = gen?.generation?.pipeline;
      const status = pipeline?.consolidacao;
      if (!status || status === "ready" || status === "failed") {
        return;
      }
      if (status === "pending") {
        pendingChecks += 1;
        if (pendingChecks >= 4) {
          return;
        }
      } else {
        pendingChecks = 0;
      }
      if (attempt < POLL_ATTEMPTS - 1) {
        await new Promise((resolve) => window.setTimeout(resolve, POLL_DELAY_MS));
      }
    }
  }

  async function generate() {
    setMaking(true);
    setStatus("");
    try {
      for (let attempt = 0; attempt < 40; attempt += 1) {
        await waitConsolidationPipeline(quizId);
        const payload = await loadScore({ quizId, generate: true, includePartial: true });
        if (payload?.status === "partial" && payload.stage_reviews) {
          setScore((current) => ({ ...(current || {}), partial: true, stage_reviews: payload.stage_reviews }));
          if (attempt < 39) {
            await new Promise((resolve) => window.setTimeout(resolve, 1500));
            continue;
          }
        }
        if (payload?.status === "preparing") {
          if (attempt < 39) continue;
          setStatus("Ainda estamos fechando a nota com base na defesa. Espere um pouco e tente de novo.");
          return;
        }
        if (payload?.areas) {
          setScore(payload);
          return;
        }
        const cached = await loadScore({ quizId }).catch(() => null);
        if (cached?.areas) {
          setScore(cached);
          return;
        }
        if (attempt < 39) {
          await new Promise((resolve) => window.setTimeout(resolve, 1500));
        } else {
          setStatus(payload?.error || "Não foi possível fechar a nota. Tente de novo.");
        }
      }
    } catch {
      setStatus("Não foi possível fechar a nota.");
    } finally {
      setMaking(false);
    }
  }

  const note = score
    ? (score.message && !looksEnglish(score.message) && !/(praticar|estudar|exercíc|exercic|fundamento)/i.test(score.message)
      ? score.message
      : fallbackMessage(score.average ?? 0))
    : "";
  const strengths = score ? inPortuguese(score.strengths, PT_STRENGTHS) : [];
  const weaknesses = score
    ? inPortuguese(
        score.weaknesses,
        [...(score.areas ?? [])]
          .sort((a, b) => a.score - b.score)
          .slice(0, 8)
          .map((area) => `${area.name} ficou em ${area.score}: o material entregue não sustenta esse tema.`),
      )
    : [];
  const nextLine = score && score.next && !looksEnglish(score.next)
    ? score.next
    : "Refaça um fluxo pequeno de ponta a ponta: contrato, validação, erro e um teste.";

  if (!resultsAccepted && !score?.areas?.length && !score?.stage_reviews) {
    return (
      <PhaseGate
        step="Próxima fase · Resultado"
        kicker="Resultado"
        title="Como vão ser as notas."
        lead=""
        points={[
          "As notas usam quiz, debug, laboratório, terminal, chat da IA e defesa.",
          "Você vê pontos fortes, lacunas e justificativa por etapa.",
          "A consolidação pode levar um minuto; ao concordar, acompanhamos o progresso.",
        ]}
        accepted={false}
        pending={false}
        loadingText="Preparando suas notas."
        onAgree={() => setResultsAccepted(true)}
      />
    );
  }

  return (
    <main className="result-flow">
      {!score?.areas?.length && resultsAccepted && (
        <section className="result-slide">
          <div className="wrap wait-loading">
            {making && <span className="spinner" aria-hidden="true" />}
            <p className="kicker">Resultado</p>
            <h1>Preparando seus resultados.</h1>
            <p>Consolidando quiz, debug, laboratório, terminal, chat e defesa. Isso pode levar um minuto.</p>
            {score?.stage_reviews && (
              <ul className="result-partial">
                {Object.entries(score.stage_reviews).map(([stage, review]) => (
                  <li key={stage}>
                    <strong>{stage}</strong>: {review.score} — {review.justification}
                  </li>
                ))}
              </ul>
            )}
            {status && <p className="status">{status}</p>}
            {!making && status && (
              <div className="flow-actions">
                <button className="btn btn-primary" type="button" onClick={generate} disabled={!quizId}>
                  Tentar de novo <span aria-hidden="true">→</span>
                </button>
              </div>
            )}
          </div>
        </section>
      )}
      {score?.areas?.length && (
        <>
          <section className="result-slide">
            <div className="wrap result-hero">
              <div>
                <p className="kicker">Resultado</p>
                <p className="result-level">{score.level}</p>
                <h1>{score.average}</h1>
                <p className="lead">Sua nota em cada tema, ao lado da escala de referência.</p>
                <table className="result-table">
                  <thead>
                    <tr>
                      <th>Tema</th>
                      <th>Você</th>
                      <th>Escala</th>
                      <th>Diferença</th>
                    </tr>
                  </thead>
                  <tbody>
                    {score.areas.map((area) => {
                      const market = MARKET[area.name] ?? 55;
                      const gap = area.score - market;
                      return (
                        <tr key={area.name}>
                          <td>{area.name}</td>
                          <td>{area.score}</td>
                          <td>{market}</td>
                          <td className={gap >= 0 ? "is-up" : "is-down"}>{gap > 0 ? `+${gap}` : gap}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <div className="result-graphs">
                <figure className="chart-card">
                  <figcaption>
                    <span><i className="swatch you" /> Você</span>
                    <span><i className="swatch avg" /> Escala</span>
                  </figcaption>
                  <BarChart areas={score.areas} />
                </figure>
                <figure className="chart-card">
                  <figcaption>
                    <span><i className="swatch you" /> Você</span>
                    <span>Clique num cargo para comparar</span>
                  </figcaption>
                  <LevelLines areas={score.areas} you={score.average ?? 0} level={score.level ?? ""} />
                </figure>
              </div>
            </div>
            <a className="discover" href="#leitura">
              Descubra mais
              <span aria-hidden="true">↓</span>
            </a>
          </section>
          <section className="result-slide is-roomy" id="leitura">
            <div className="wrap reading-page">
              <header className="reading-head">
                <p className="kicker">Leitura da prova</p>
                <p className="reading-note">{note}</p>
                <ul className="reading-stats">
                  <li><b>{score.level}</b><span>Faixa</span></li>
                  <li><b>{score.average}</b><span>Média geral</span></li>
                  <li><b>{score.areas.filter((area) => area.score >= (MARKET[area.name] ?? 55)).length}/{score.areas.length}</b><span>Temas na escala ou acima</span></li>
                  <li><b>{[...score.areas].sort((a, b) => a.score - b.score)[0]?.name}</b><span>Tema mais baixo</span></li>
                </ul>
              </header>
              <QuizReviewSection items={score.quizReview || []} summary={score.quizSummary} />
              {score.justificativa_notas ? <StageJustificationsSection blocks={score.justificativa_notas} /> : null}
              <div className="reading">
                <div className="reading-side">
                  <h2>Pontos fortes</h2>
                  {strengths.map((item) => <p className="bubble" key={item}>{item}</p>)}
                </div>
                <div className="reading-mid">
                  <h2>O que pesou</h2>
                  <ol>
                    {[...score.areas].sort((a, b) => a.score - b.score).slice(0, 5).map((area) => (
                      <li key={area.name}>
                        <span>{area.name}</span>
                        <b>{area.score}</b>
                      </li>
                    ))}
                  </ol>
                  {nextLine && <p className="reading-next">{nextLine}</p>}
                </div>
                <div className="reading-side">
                  <h2>Pontos fracos</h2>
                  {weaknesses.map((item) => <p className="bubble" key={item}>{item}</p>)}
                </div>
              </div>
              <div className="reading-actions">
                <button
                  className="btn btn-primary"
                  type="button"
                  onClick={async () => {
                    setPanel("cert");
                    if (issuingCertificateRef.current) return;
                    issuingCertificateRef.current = true;
                    setIssuingCertificate(true);
                    setCertificateIssueError("");
                    try {
                      const issued = await issueCertificate(quizId);
                      if (issued?.error) {
                        setCertificateIssueError(issued.error);
                      } else if (issued?.id) {
                        setCertId(issued.id);
                        setCertificateSummary(issued.payload || null);
                      } else {
                        setCertificateIssueError("Não foi possível gerar a verificação do certificado.");
                      }
                    } catch (error) {
                      setCertificateIssueError(error instanceof Error ? error.message : "Não foi possível gerar a verificação do certificado.");
                    } finally {
                      issuingCertificateRef.current = false;
                      setIssuingCertificate(false);
                    }
                  }}
                  disabled={issuingCertificate}
                >
                  {issuingCertificate ? "Gerando certificado…" : "Gerar verificação / certificado"}
                </button>
                {hasPath ? (
                  <a className="btn btn-line" href="/trilha">
                    Abrir trilha de estudos
                  </a>
                ) : (
                  <button className="btn btn-line" type="button" onClick={() => setPanel("locked")}>
                    Gerar trilha de estudos
                  </button>
                )}
                <a className="btn btn-line" href="/home">Voltar</a>
              </div>
              <p className="result-scale">
                Aviso de faixa. Até 10, iniciante. Até 55, júnior. Até 85, pleno. Até 95, sênior. Acima disso, tech lead.
              </p>
            </div>
            {panel && (
              <div className="result-panel" role="dialog" aria-modal="true" aria-labelledby="result-panel-title" onClick={() => setPanel("")}>
                <div className={panel === "cert" ? "cert" : "path-card"} onClick={(event) => event.stopPropagation()}>
                  {panel === "locked" ? (
                    <>
                      <p className="kicker">Plano Membro</p>
                      <h2 id="result-panel-title">A trilha de estudos entra no Membro.</h2>
                      <p>No Free você vê a nota, os pontos fortes e o certificado. A ordem do que estudar depois da prova é do plano de R$ 30 por mês.</p>
                      <div className="flow-actions">
                        <a className="btn btn-primary" href="/planos">Ver planos</a>
                        <button className="btn btn-line" type="button" onClick={() => setPanel("")}>Fechar</button>
                      </div>
                    </>
                  ) : panel === "cert" ? (
                    <div className="cert-confirmation">
                      {certId ? <span className="cert-confirmation-check" aria-hidden="true">✓</span> : null}
                      <h2 id="result-panel-title">{certId ? "Certificado emitido" : issuingCertificate ? "Emitindo certificado…" : "Não foi possível emitir"}</h2>
                      {certId ? (
                        <>
                          <p className="cert-confirmation-track">
                            {TRACK_LABEL[certificateSummary?.track || ""] || certificateSummary?.track || "Avaliação"}
                            {certificateSummary?.level ? ` · ${certificateSummary.level}` : ""}
                          </p>
                          <p className="cert-result-validation">
                            {formatWhen(certificateSummary?.issued_at) || new Date().toLocaleDateString("pt-BR")}
                            {" · Validação: "}{certificateSummary?.validation_confidence?.level || score.validation_confidence?.level || "inconclusiva"}
                          </p>
                        </>
                      ) : null}
                      {issuingCertificate && !certificateIssueError ? <p className="cert-confirmation-status" role="status">Aguarde enquanto preparamos seu certificado.</p> : null}
                      {certificateIssueError ? <p className="cert-result-error" role="alert">{certificateIssueError}</p> : null}
                      <div className="flow-actions cert-result-actions">
                        {certId ? (
                          <Link ref={(element) => { certificatePrimaryActionRef.current = element; }} className="btn btn-primary" href="/conta#certificado">Ver certificado</Link>
                        ) : (
                          <button
                            ref={(element) => { certificatePrimaryActionRef.current = element; }}
                            className="btn btn-primary"
                            type="button"
                            aria-disabled="true"
                            onClick={() => undefined}
                          >
                            {issuingCertificate ? "Gerando certificado…" : "Ver certificado"}
                          </button>
                        )}
                        <button className="btn btn-line" type="button" onClick={() => setPanel("")}>Fechar</button>
                      </div>
                    </div>
                  ) : (
                    <>
                      <p className="kicker">Trilha de estudos</p>
                      <h2 id="result-panel-title">O próximo passo, na ordem do que mais faltou.</h2>
                      <ol className="path-list">
                        {[...score.areas].sort((a, b) => a.score - b.score).slice(0, 6).map((area, index) => (
                          <li key={area.name}>
                            <span>{String(index + 1).padStart(2, "0")}</span>
                            <div>
                              <strong>{area.name}</strong>
                              <p>Nota {area.score}. Suba esse tema antes de avançar no resto.</p>
                            </div>
                          </li>
                        ))}
                      </ol>
                      {nextLine && <p>{nextLine}</p>}
                      <div className="flow-actions">
                        <button className="btn btn-primary" type="button" onClick={() => setPanel("")}>Voltar</button>
                        <button className="btn btn-line" type="button" onClick={() => setPanel("")}>Fechar</button>
                      </div>
                    </>
                  )}
                </div>
              </div>
            )}
          </section>
        </>
      )}
    </main>
  );
}

export default function ResultadoPage() {
  return (
    <Suspense fallback={<main className="result-flow" />}>
      <Resultado />
    </Suspense>
  );
}
