"use client";

import { Suspense, useEffect, useState } from "react";
import { AccountBar } from "@/components/account-bar";
import { InternalBackButton } from "@/components/navigation/route-history";
import { fetchRanking, publicAvatarUrl } from "@/lib/api";

const DEFAULT_AVATAR = "/images/brand/avatar-default.svg";
const FACE = ["#6b4f3a", "#5b3d8f", "#c47a1a", "#2d6a4f", "#3d5a80", "#8a3a4a", "#4a6741"];
const TABS = [
  { id: "fullstack", label: "Full stack" },
  { id: "ai", label: "AI" },
  { id: "data", label: "Data" },
] as const;

type Entry = {
  slug: string;
  name: string;
  headline: string;
  has_avatar: boolean;
  initials?: string;
  highest: number;
  average: number | null;
  completed: number;
  level?: string | null;
};

function colorFor(slug: string) {
  let total = 0;
  for (const char of slug) total += char.charCodeAt(0);
  return FACE[total % FACE.length];
}

function Face({ entry, size = 48 }: { entry: Entry; size?: number }) {
  if (entry.has_avatar) {
    return (
      <img
        className="board-face"
        src={publicAvatarUrl(entry.slug)}
        alt=""
        width={size}
        height={size}
        onError={(event) => {
          event.currentTarget.src = DEFAULT_AVATAR;
        }}
      />
    );
  }
  return (
    <span className="board-face is-letter" style={{ width: size, height: size, background: colorFor(entry.slug) }}>
      {entry.initials || entry.name.trim().slice(0, 1).toUpperCase() || "?"}
    </span>
  );
}

function RankingScreen() {
  const [track, setTrack] = useState<(typeof TABS)[number]["id"]>("fullstack");
  const [entries, setEntries] = useState<Entry[]>([]);
  const [ranked, setRanked] = useState(0);
  const [completed, setCompleted] = useState(0);
  const [pending, setPending] = useState(0);
  const [status, setStatus] = useState("Abrindo o ranking.");

  useEffect(() => {
    let alive = true;
    setStatus("Abrindo o ranking.");
    fetchRanking(track)
      .then((payload) => {
        if (!alive) return;
        if (payload.error) {
          setEntries([]);
          setStatus(payload.error);
          return;
        }
        setEntries(Array.isArray(payload.entries) ? payload.entries.slice(0, 100) : []);
        setRanked(Number(payload.ranked || 0));
        setCompleted(Number(payload.completed || 0));
        setPending(Number(payload.pending || 0));
        setStatus("");
      })
      .catch(() => {
        if (!alive) return;
        setEntries([]);
        setStatus("Não foi possível abrir o ranking.");
      });
    return () => {
      alive = false;
    };
  }, [track]);

  const first = entries[0];
  const second = entries[1];
  const third = entries[2];
  const rest = entries.slice(3);
  const empty = !status && entries.length === 0;

  return (
    <main className="flow exam board-page">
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
            <a href="/home">Início</a>
            <a href="/trilha">Trilhas</a>
            <AccountBar compact />
          </div>
        </div>
      </header>
      <div className="wrap board">
        <header className="board-head">
          <h1>Ranking</h1>
          <p>
            A nota da prova desta trilha. Quem termina e deixa o perfil público entra no quadro. Só os 100 primeiros
            aparecem.
          </p>
          <div className="board-tabs" role="tablist" aria-label="Trilhas">
            {TABS.map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={track === tab.id}
                className={track === tab.id ? "is-on" : undefined}
                onClick={() => setTrack(tab.id)}
              >
                {tab.label}
              </button>
            ))}
          </div>
          <p className="board-meta">
            {ranked.toLocaleString("pt-BR")} no ranking · {completed.toLocaleString("pt-BR")}{" "}
            {completed === 1 ? "prova concluída" : "provas concluídas"} · {pending.toLocaleString("pt-BR")} em
            andamento
          </p>
        </header>

        {status ? <p className="board-status">{status}</p> : null}
        {empty ? <p className="board-status">Ninguém nesta trilha ainda. Termine a prova e deixe o perfil público.</p> : null}

        {first ? (
          <div className="board-podium">
            <div className={`board-place is-2${second ? "" : " is-empty"}`}>
              {second ? (
                <a href={`/u/${second.slug}`}>
                  <Face entry={second} size={72} />
                  <strong>{second.name}</strong>
                  <b>{Math.round(second.highest)} pts</b>
                  <span>
                    {second.completed} {second.completed === 1 ? "prova" : "provas"}
                    {second.level ? ` · ${second.level}` : ""}
                  </span>
                </a>
              ) : (
                <span className="board-face is-letter is-void"> </span>
              )}
              <div className="board-block">2</div>
            </div>
            <div className="board-place is-1">
              <a href={`/u/${first.slug}`}>
                <Face entry={first} size={92} />
                <strong>{first.name}</strong>
                <b>{Math.round(first.highest)} pts</b>
                <span>
                  {first.completed} {first.completed === 1 ? "prova" : "provas"}
                  {first.level ? ` · ${first.level}` : ""}
                </span>
              </a>
              <div className="board-block">1</div>
            </div>
            <div className={`board-place is-3${third ? "" : " is-empty"}`}>
              {third ? (
                <a href={`/u/${third.slug}`}>
                  <Face entry={third} size={72} />
                  <strong>{third.name}</strong>
                  <b>{Math.round(third.highest)} pts</b>
                  <span>
                    {third.completed} {third.completed === 1 ? "prova" : "provas"}
                    {third.level ? ` · ${third.level}` : ""}
                  </span>
                </a>
              ) : (
                <span className="board-face is-letter is-void"> </span>
              )}
              <div className="board-block">3</div>
            </div>
          </div>
        ) : null}

        {rest.length > 0 ? (
          <ol className="board-list" start={4}>
            {rest.map((entry, index) => (
              <li key={entry.slug}>
                <a className="board-row" href={`/u/${entry.slug}`}>
                  <span className="board-pos">{index + 4}</span>
                  <Face entry={entry} size={44} />
                  <strong>{entry.name}</strong>
                  <span className="board-badges">
                    <i>
                      {entry.completed} {entry.completed === 1 ? "prova" : "provas"}
                    </i>
                    {entry.level ? <i className="is-level">{entry.level}</i> : null}
                  </span>
                  <b>{Math.round(entry.highest).toLocaleString("pt-BR")} pts</b>
                </a>
              </li>
            ))}
          </ol>
        ) : null}
      </div>
    </main>
  );
}

export default function RankingPage() {
  return (
    <Suspense
      fallback={
        <main className="flow">
          <div className="wrap">
            <p>Abrindo o ranking.</p>
          </div>
        </main>
      }
    >
      <RankingScreen />
    </Suspense>
  );
}
