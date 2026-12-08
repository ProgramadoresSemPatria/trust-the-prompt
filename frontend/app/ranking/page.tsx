"use client";

import { Suspense, useEffect, useState } from "react";
import { AccountBar } from "@/components/account-bar";
import { fetchRanking, publicAvatarUrl } from "@/lib/api";

const DEFAULT_AVATAR = "/images/brand/avatar-default.svg";

type Entry = {
  slug: string;
  name: string;
  headline: string;
  has_avatar: boolean;
  highest: number;
  average: number | null;
  completed: number;
  level?: string | null;
};

function RankingScreen() {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [status, setStatus] = useState("Abrindo o ranking.");

  useEffect(() => {
    fetchRanking()
      .then((payload) => {
        if (payload.error) {
          setStatus(payload.error);
          return;
        }
        setEntries(Array.isArray(payload.entries) ? payload.entries : []);
        setStatus("");
      })
      .catch(() => setStatus("Não foi possível abrir o ranking."));
  }, []);

  return (
    <main className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <a className="logo" href="/home">
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>
          <div className="exam-bar-meta">
            <a href="/home">Início</a>
            <AccountBar compact />
          </div>
        </div>
      </header>
      <div className="wrap pick">
        <div className="section-head">
          <p className="kicker">Ranking</p>
          <div className="section-title">
            <h1>Quem já mostrou o código.</h1>
            <p>Perfil público, prova concluída. A ordem é a maior nota. O nome só aparece se a pessoa liberou.</p>
          </div>
        </div>
        {status ? <p className="lead">{status}</p> : null}
        {!status && entries.length === 0 ? (
          <p className="lead">Ainda não há ninguém no ranking. Termine uma prova e deixe o perfil público.</p>
        ) : null}
        <ol className="rank-list">
          {entries.map((entry, index) => (
            <li key={entry.slug}>
              <a className="rank-row" href={`/u/${entry.slug}`}>
                <span className="rank-pos">{String(index + 1).padStart(2, "0")}</span>
                <img
                  className="rank-photo"
                  src={entry.has_avatar ? publicAvatarUrl(entry.slug) : DEFAULT_AVATAR}
                  alt=""
                />
                <div className="rank-who">
                  <strong>{entry.name}</strong>
                  <p>{entry.headline || entry.level || "Perfil público"}</p>
                </div>
                <div className="rank-score">
                  <b>{Math.round(entry.highest)}</b>
                  <span>{entry.level || "Nota"}</span>
                </div>
              </a>
            </li>
          ))}
        </ol>
      </div>
    </main>
  );
}

export default function RankingPage() {
  return (
    <Suspense fallback={<main className="flow"><div className="wrap"><p>Abrindo o ranking.</p></div></main>}>
      <RankingScreen />
    </Suspense>
  );
}
