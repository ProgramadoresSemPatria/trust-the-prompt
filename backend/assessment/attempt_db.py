"""SQLite da prova em andamento. A sessão inteira fica aqui; a nota não apaga o registro."""

import json
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "var" / "attempts.db"
LEGACY = DB.parent / "sessions.json"


def _connect() -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB, timeout=20)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA busy_timeout=30000")
    connection.execute("PRAGMA synchronous=NORMAL")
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
        CREATE TABLE IF NOT EXISTS session_kv (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS assessment_item (
            quiz_id TEXT NOT NULL,
            phase TEXT NOT NULL,
            slot INTEGER NOT NULL,
            source TEXT,
            status TEXT NOT NULL DEFAULT 'pendente',
            content TEXT,
            attempts INTEGER NOT NULL DEFAULT 0,
            last_error TEXT,
            prompt_version TEXT,
            used_fallback INTEGER NOT NULL DEFAULT 0,
            rubric_version TEXT,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL,
            PRIMARY KEY (quiz_id, phase, slot)
        );
        CREATE INDEX IF NOT EXISTS idx_assessment_item_status
            ON assessment_item(quiz_id, phase, status);
        CREATE TABLE IF NOT EXISTS assessment_items (
            session_id TEXT NOT NULL,
            phase TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT '',
            slot INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pendente',
            content TEXT,
            attempts INTEGER NOT NULL DEFAULT 0,
            last_error TEXT,
            prompt_version TEXT,
            rubric_version TEXT,
            is_fallback INTEGER NOT NULL DEFAULT 0,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL,
            PRIMARY KEY (session_id, phase, source, slot)
        );
        CREATE INDEX IF NOT EXISTS idx_assessment_items_session_phase_status
            ON assessment_items(session_id, phase, status);
        """
    )
    _migrate_assessment_items(connection)
    return connection


def _migrate_assessment_items(connection: sqlite3.Connection) -> None:
    row = connection.execute("SELECT COUNT(*) FROM assessment_items").fetchone()
    if row and int(row[0]) > 0:
        return
    legacy = connection.execute(
        "SELECT quiz_id, phase, slot, source, status, content, attempts, last_error, "
        "prompt_version, used_fallback, rubric_version, created_at, updated_at FROM assessment_item"
    ).fetchall()
    if not legacy:
        return
    for item in legacy:
        (
            quiz_id,
            phase,
            slot,
            source,
            status,
            content,
            attempts,
            last_error,
            prompt_version,
            used_fallback,
            rubric_version,
            created_at,
            updated_at,
        ) = item
        connection.execute(
            """
            INSERT INTO assessment_items (
                session_id, phase, source, slot, status, content, attempts, last_error,
                prompt_version, rubric_version, is_fallback, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id, phase, source, slot) DO NOTHING
            """,
            (
                quiz_id,
                phase,
                str(source or ""),
                int(slot),
                status,
                content,
                int(attempts or 0),
                last_error,
                prompt_version,
                rubric_version or "",
                int(used_fallback or 0),
                created_at,
                updated_at,
            ),
        )
    connection.commit()


def load_session_map() -> dict:
    connection = _connect()
    try:
        rows = connection.execute("SELECT key, value FROM session_kv").fetchall()
        if rows:
            return {key: json.loads(value) for key, value in rows}
        if LEGACY.exists():
            data = json.loads(LEGACY.read_text(encoding="utf-8") or "{}")
            if isinstance(data, dict) and data:
                _write_session_map(connection, data)
                connection.commit()
                return data
        return {}
    finally:
        connection.close()


def _matching_items(data: dict, prefix: str | None) -> list[tuple[str, object]]:
    items = [(str(key), value) for key, value in data.items()]
    if not prefix:
        return items
    return [(key, value) for key, value in items if key == prefix or key.startswith(prefix + ":")]


def _write_session_map(connection: sqlite3.Connection, data: dict, prefix: str | None = None) -> None:
    items = _matching_items(data, prefix)
    if not items:
        return
    connection.executemany(
        """
        INSERT INTO session_kv (key, value) VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        [(key, json.dumps(value, ensure_ascii=False)) for key, value in items],
    )


def save_session_map(data: dict, prefix: str | None = None) -> None:
    connection = _connect()
    try:
        _write_session_map(connection, data, prefix)
        connection.commit()
    finally:
        connection.close()


def drop_session_prefix(prefix: str) -> None:
    connection = _connect()
    try:
        connection.execute("DELETE FROM session_kv WHERE key = ? OR key LIKE ?", (prefix, prefix + ":%"))
        connection.execute("DELETE FROM assessment_item WHERE quiz_id = ?", (prefix,))
        connection.execute("DELETE FROM assessment_items WHERE session_id = ?", (prefix,))
        connection.execute("DELETE FROM attempt WHERE quiz_id = ?", (prefix,))
        connection.commit()
    finally:
        connection.close()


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
