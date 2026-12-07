"""Um SQLite para a prova em andamento. Some quando a defesa termina."""

import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "var" / "attempts.db"


def _connect() -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS attempt (
            quiz_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            area TEXT,
            languages TEXT,
            correct INTEGER,
            total INTEGER
        );
        CREATE TABLE IF NOT EXISTS answer (
            quiz_id TEXT NOT NULL,
            question_id TEXT NOT NULL,
            choice INTEGER,
            PRIMARY KEY (quiz_id, question_id),
            FOREIGN KEY (quiz_id) REFERENCES attempt(quiz_id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS fix (
            quiz_id TEXT NOT NULL,
            task_id TEXT NOT NULL,
            code TEXT,
            PRIMARY KEY (quiz_id, task_id),
            FOREIGN KEY (quiz_id) REFERENCES attempt(quiz_id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS source_file (
            quiz_id TEXT NOT NULL,
            name TEXT NOT NULL,
            code TEXT,
            PRIMARY KEY (quiz_id, name),
            FOREIGN KEY (quiz_id) REFERENCES attempt(quiz_id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS defense_pick (
            quiz_id TEXT NOT NULL,
            question_id TEXT NOT NULL,
            option_id TEXT,
            PRIMARY KEY (quiz_id, question_id),
            FOREIGN KEY (quiz_id) REFERENCES attempt(quiz_id) ON DELETE CASCADE
        );
        """
    )
    return connection


def sync_attempt(sessions: dict, quiz_id: str, user_id: str = "") -> None:
    meta = sessions.get(quiz_id + ":meta") or {}
    state = sessions.get(quiz_id + ":state") or {}
    owner = user_id or str(meta.get("userId") or "")
    if not owner:
        owner = "anon"
    connection = _connect()
    try:
        connection.execute(
            """
            INSERT INTO attempt (quiz_id, user_id, area, languages, correct, total)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(quiz_id) DO UPDATE SET
                user_id = excluded.user_id,
                area = excluded.area,
                languages = excluded.languages,
                correct = excluded.correct,
                total = excluded.total
            """,
            (
                quiz_id,
                owner,
                meta.get("area"),
                ",".join(state.get("languages") or meta.get("languages") or []),
                state.get("correct"),
                state.get("total"),
            ),
        )
        for item in state.get("answers") or []:
            connection.execute(
                """
                INSERT INTO answer (quiz_id, question_id, choice) VALUES (?, ?, ?)
                ON CONFLICT(quiz_id, question_id) DO UPDATE SET choice = excluded.choice
                """,
                (quiz_id, str(item.get("id")), item.get("choice")),
            )
        for item in sessions.get(quiz_id + ":fixes") or []:
            connection.execute(
                """
                INSERT INTO fix (quiz_id, task_id, code) VALUES (?, ?, ?)
                ON CONFLICT(quiz_id, task_id) DO UPDATE SET code = excluded.code
                """,
                (quiz_id, str(item.get("id")), item.get("code")),
            )
        project = sessions.get(quiz_id + ":project") or {}
        files = project.get("files") or (sessions.get(quiz_id + ":project-brief") or {}).get("files") or []
        for item in files:
            if not isinstance(item, dict):
                continue
            connection.execute(
                """
                INSERT INTO source_file (quiz_id, name, code) VALUES (?, ?, ?)
                ON CONFLICT(quiz_id, name) DO UPDATE SET code = excluded.code
                """,
                (quiz_id, str(item.get("name") or "arquivo"), item.get("code")),
            )
        connection.commit()
    finally:
        connection.close()


def save_defense(quiz_id: str, picks: list) -> None:
    connection = _connect()
    try:
        for item in picks:
            connection.execute(
                """
                INSERT INTO defense_pick (quiz_id, question_id, option_id) VALUES (?, ?, ?)
                ON CONFLICT(quiz_id, question_id) DO UPDATE SET option_id = excluded.option_id
                """,
                (quiz_id, str(item.get("id")), str(item.get("text") or item.get("option") or "")),
            )
        connection.commit()
    finally:
        connection.close()


def drop_attempt(quiz_id: str) -> None:
    connection = _connect()
    try:
        connection.execute("DELETE FROM attempt WHERE quiz_id = ?", (quiz_id,))
        connection.commit()
    finally:
        connection.close()
