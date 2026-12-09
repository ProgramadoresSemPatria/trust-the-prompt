"use client";

import { useState } from "react";

type Mark = "x" | "o" | null;

const LINES = [
  [0, 1, 2],
  [3, 4, 5],
  [6, 7, 8],
  [0, 3, 6],
  [1, 4, 7],
  [2, 5, 8],
  [0, 4, 8],
  [2, 4, 6],
];

function winner(board: Mark[]): Mark {
  for (const [a, b, c] of LINES) {
    const mark = board[a];
    if (mark && mark === board[b] && mark === board[c]) return mark;
  }
  return null;
}

function emptyBoard(): Mark[] {
  return Array(9).fill(null);
}

export function WaitTicTacToe() {
  const [board, setBoard] = useState<Mark[]>(emptyBoard);
  const [note, setNote] = useState("Você é X. O sistema joga O numa casa vazia, ao acaso.");

  function play(index: number) {
    if (board[index] || winner(board) || board.every(Boolean)) return;
    const next = board.slice();
    next[index] = "x";
    const open = next.flatMap((cell, cellIndex) => (cell ? [] : [cellIndex]));
    if (!winner(next) && open.length) {
      next[open[Math.floor(Math.random() * open.length)]] = "o";
    }
    const mark = winner(next);
    if (mark === "x") setNote("Você ganhou.");
    else if (mark === "o") setNote("O sistema ganhou.");
    else if (next.every(Boolean)) setNote("Empate.");
    else setNote("Sua vez.");
    setBoard(next);
  }

  return (
    <div className="wait-game">
      <p>Gerando seus códigos. Espere um pouco.</p>
      <div className="wait-board" role="grid" aria-label="Jogo da velha">
        {board.map((cell, index) => (
          <button key={index} type="button" onClick={() => play(index)} disabled={Boolean(cell) || Boolean(winner(board))}>
            {cell || ""}
          </button>
        ))}
      </div>
      <p>{note}</p>
      {(winner(board) || board.every(Boolean)) && (
        <button className="btn btn-primary" type="button" onClick={() => { setBoard(emptyBoard()); setNote("Você é X. O sistema joga O numa casa vazia, ao acaso."); }}>
          Jogar de novo
        </button>
      )}
    </div>
  );
}
