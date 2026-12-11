"""Itens de avaliação por slot (persistência + ensure_items)."""

from __future__ import annotations

import json
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable

import attempt_db

logger = logging.getLogger(__name__)

ITEM_STATUS_PENDENTE = "pendente"
ITEM_STATUS_GERANDO = "gerando"
ITEM_STATUS_PRONTO = "pronto"
ITEM_STATUS_FALHOU = "falhou"

PHASE_QUIZ = "quiz"
PHASE_DEBUG = "debug"
PHASE_LAB_BRIEF = "lab_brief"
PHASE_LAB_OBJECTIVE = "lab_objetivo"
PHASE_LAB_CHANGE = "lab_mudanca"
PHASE_DEFENSE = "defense"
PHASE_RESULT_EVAL = "result_eval"
PHASE_RESULT = "result"

RESULT_SLOT_QUIZ = 0
RESULT_SLOT_DEBUG = 1
RESULT_SLOT_LAB = 2
RESULT_SLOT_DEFESA = 3
RESULT_SLOT_CONSOLIDATE = 4

MAX_SLOT_ATTEMPTS = 3


def _max_slot_attempts() -> int:
    try:
        from phase_deadline import fast_assessment_enabled

        if fast_assessment_enabled():
            return max(1, int(__import__("os").environ.get("FAST_MAX_SLOT_ATTEMPTS", "1")))
    except Exception:
        pass
    return MAX_SLOT_ATTEMPTS


def _generating_timeout_seconds() -> float:
    minutes = float(os.environ.get("ITEM_GENERATING_TIMEOUT_MINUTES", "10"))
    return max(60.0, minutes * 60.0)


def _row_to_item(row: tuple) -> dict:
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
    ) = row
    parsed = None
    if content:
        try:
            parsed = json.loads(content)
        except (TypeError, json.JSONDecodeError):
            parsed = content
    return {
        "quiz_id": quiz_id,
        "phase": phase,
        "slot": int(slot),
        "source": source,
        "status": status,
        "content": parsed,
        "attempts": int(attempts or 0),
        "last_error": last_error or "",
        "prompt_version": prompt_version or "",
        "used_fallback": bool(used_fallback),
        "rubric_version": rubric_version or "",
        "created_at": created_at,
        "updated_at": updated_at,
    }


def _sync_legacy_row_to_v2(connection, quiz_id: str, phase: str, slot: int) -> None:
    row = connection.execute(
        """
        SELECT quiz_id, phase, slot, source, status, content, attempts, last_error,
               prompt_version, used_fallback, rubric_version, created_at, updated_at
        FROM assessment_item WHERE quiz_id = ? AND phase = ? AND slot = ?
        """,
        (str(quiz_id), phase, int(slot)),
    ).fetchone()
    if not row:
        return
    (
        _qid,
        ph,
        sl,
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
    ) = row
    connection.execute(
        """
        INSERT INTO assessment_items (
            session_id, phase, source, slot, status, content, attempts, last_error,
            prompt_version, rubric_version, is_fallback, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(session_id, phase, source, slot) DO UPDATE SET
            status = excluded.status,
            content = excluded.content,
            attempts = excluded.attempts,
            last_error = excluded.last_error,
            prompt_version = excluded.prompt_version,
            rubric_version = excluded.rubric_version,
            is_fallback = excluded.is_fallback,
            updated_at = excluded.updated_at
        """,
        (
            str(quiz_id),
            ph,
            str(source or ""),
            int(sl),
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


def uses_item_store(quiz_id: str) -> bool:
    connection = attempt_db._connect()
    try:
        row = connection.execute(
            "SELECT COUNT(*) FROM assessment_item WHERE quiz_id = ?",
            (str(quiz_id),),
        ).fetchone()
        if row and int(row[0]) > 0:
            return True
        row2 = connection.execute(
            "SELECT COUNT(*) FROM assessment_items WHERE session_id = ?",
            (str(quiz_id),),
        ).fetchone()
        return bool(row2 and int(row2[0]) > 0)
    finally:
        connection.close()


def ensure_item_rows(quiz_id: str, phase: str, slot_count: int, *, sources: list[str | None] | None = None) -> None:
    now = time.time()
    connection = attempt_db._connect()
    try:
        for slot in range(slot_count):
            source = (sources[slot] if sources and slot < len(sources) else None) or None
            connection.execute(
                """
                INSERT INTO assessment_item (
                    quiz_id, phase, slot, source, status, content, attempts, last_error,
                    prompt_version, used_fallback, rubric_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, NULL, 0, '', '', 0, '', ?, ?)
                ON CONFLICT(quiz_id, phase, slot) DO NOTHING
                """,
                (quiz_id, phase, slot, source, ITEM_STATUS_PENDENTE, now, now),
            )
            _sync_legacy_row_to_v2(connection, quiz_id, phase, slot)
        connection.commit()
    finally:
        connection.close()


def release_stale_generating(quiz_id: str | None = None) -> int:
    cutoff = time.time() - _generating_timeout_seconds()
    connection = attempt_db._connect()
    try:
        if quiz_id:
            cur = connection.execute(
                """
                UPDATE assessment_item
                SET status = ?, last_error = 'timeout gerando', updated_at = ?
                WHERE quiz_id = ? AND status = ? AND updated_at < ?
                """,
                (ITEM_STATUS_PENDENTE, time.time(), str(quiz_id), ITEM_STATUS_GERANDO, cutoff),
            )
        else:
            cur = connection.execute(
                """
                UPDATE assessment_item
                SET status = ?, last_error = 'timeout gerando', updated_at = ?
                WHERE status = ? AND updated_at < ?
                """,
                (ITEM_STATUS_PENDENTE, time.time(), ITEM_STATUS_GERANDO, cutoff),
            )
        connection.commit()
        return int(cur.rowcount or 0)
    finally:
        connection.close()


def list_items(quiz_id: str, phase: str) -> list[dict]:
    connection = attempt_db._connect()
    try:
        rows = connection.execute(
            """
            SELECT quiz_id, phase, slot, source, status, content, attempts, last_error,
                   prompt_version, used_fallback, rubric_version, created_at, updated_at
            FROM assessment_item
            WHERE quiz_id = ? AND phase = ?
            ORDER BY slot
            """,
            (str(quiz_id), phase),
        ).fetchall()
        return [_row_to_item(row) for row in rows]
    finally:
        connection.close()


def claim_item(quiz_id: str, phase: str, slot: int) -> bool:
    release_stale_generating(quiz_id)
    now = time.time()
    connection = attempt_db._connect()
    try:
        cur = connection.execute(
            """
            UPDATE assessment_item
            SET status = ?, updated_at = ?
            WHERE quiz_id = ? AND phase = ? AND slot = ?
              AND status IN (?, ?)
            """,
            (ITEM_STATUS_GERANDO, now, str(quiz_id), phase, int(slot), ITEM_STATUS_PENDENTE, ITEM_STATUS_FALHOU),
        )
        connection.commit()
        return int(cur.rowcount or 0) == 1
    finally:
        connection.close()


def mark_item_ready(
    quiz_id: str,
    phase: str,
    slot: int,
    content: Any,
    *,
    used_fallback: bool = False,
    prompt_version: str = "",
    force: bool = False,
) -> None:
    now = time.time()
    connection = attempt_db._connect()
    try:
        if force:
            connection.execute(
                """
                UPDATE assessment_item
                SET status = ?, content = ?, used_fallback = ?, prompt_version = ?,
                    last_error = '', updated_at = ?
                WHERE quiz_id = ? AND phase = ? AND slot = ?
                """,
                (
                    ITEM_STATUS_PRONTO,
                    json.dumps(content, ensure_ascii=False),
                    1 if used_fallback else 0,
                    prompt_version,
                    now,
                    str(quiz_id),
                    phase,
                    int(slot),
                ),
            )
            _sync_legacy_row_to_v2(connection, quiz_id, phase, int(slot))
            connection.commit()
            try:
                from perf_cache import bump_generation_cache

                bump_generation_cache(quiz_id)
            except Exception:
                pass
            return
        connection.execute(
            """
            UPDATE assessment_item
            SET status = ?, content = ?, used_fallback = ?, prompt_version = ?,
                last_error = '', updated_at = ?
            WHERE quiz_id = ? AND phase = ? AND slot = ?
            """,
            (
                ITEM_STATUS_PRONTO,
                json.dumps(content, ensure_ascii=False),
                1 if used_fallback else 0,
                prompt_version,
                now,
                str(quiz_id),
                phase,
                int(slot),
            ),
        )
        _sync_legacy_row_to_v2(connection, quiz_id, phase, int(slot))
        connection.commit()
    finally:
        connection.close()
    try:
        from perf_cache import bump_generation_cache

        bump_generation_cache(quiz_id)
    except Exception:
        pass


def mark_item_failed(quiz_id: str, phase: str, slot: int, error: str) -> None:
    now = time.time()
    connection = attempt_db._connect()
    try:
        connection.execute(
            """
            UPDATE assessment_item
            SET status = ?, attempts = attempts + 1, last_error = ?, updated_at = ?
            WHERE quiz_id = ? AND phase = ? AND slot = ?
            """,
            (ITEM_STATUS_FALHOU, str(error)[:500], now, str(quiz_id), phase, int(slot)),
        )
        connection.commit()
    finally:
        connection.close()
    try:
        from perf_cache import bump_generation_cache

        bump_generation_cache(quiz_id)
    except Exception:
        pass


def items_status_payload(quiz_id: str) -> dict:
    connection = attempt_db._connect()
    try:
        rows = connection.execute(
            """
            SELECT phase, slot, status, used_fallback
            FROM assessment_item WHERE quiz_id = ?
            ORDER BY phase, slot
            """,
            (str(quiz_id),),
        ).fetchall()
    finally:
        connection.close()
    payload: dict[str, list[dict]] = {}
    for phase, slot, status, used_fallback in rows:
        payload.setdefault(str(phase), []).append(
            {
                "slot": int(slot),
                "status": str(status),
                "ready": status == ITEM_STATUS_PRONTO,
                "used_fallback": bool(used_fallback),
            }
        )
    return payload


def _public_content(phase: str, content: Any) -> Any:
    if not isinstance(content, dict):
        return content
    if phase == PHASE_QUIZ:
        return {k: v for k, v in content.items() if k != "correct"}
    if phase == PHASE_DEFENSE:
        return {k: v for k, v in content.items() if k != "expect"}
    return content


def _stream_expected_total(phase: str) -> int | None:
    if phase == PHASE_QUIZ:
        try:
            import main as eng

            return int(eng.QUIZ_QUESTION_COUNT)
        except Exception:
            return 5
    if phase == PHASE_DEFENSE:
        try:
            import main as eng

            return int(eng.DEFENSE_COUNT)
        except Exception:
            return 6
    return None


def _stream_terminal_status(
    rows: list[dict],
    *,
    expected: int | None,
    engine_status: str = "",
) -> str:
    if engine_status == "failed":
        return "failed"
    if engine_status == "done":
        return "done"
    if engine_status == "partial":
        return "partial"
    if expected is None or expected <= 0:
        return "done" if engine_status == "done" else "running"
    scoped = [row for row in rows if int(row.get("slot", -1)) < expected]
    if len(scoped) < expected:
        return "running" if engine_status == "running" else "running"
    ready = sum(1 for row in scoped if row.get("status") == ITEM_STATUS_PRONTO)
    if ready >= expected:
        return "done"
    if engine_status in ("done", "partial", "failed"):
        return engine_status
    if any(row.get("status") == ITEM_STATUS_GERANDO for row in scoped):
        return "running"
    if any(row.get("status") in (ITEM_STATUS_PENDENTE, ITEM_STATUS_FALHOU) for row in scoped):
        return "running"
    return "partial"


def items_stream_payload(quiz_id: str, phase: str, *, after: int = -1) -> dict:
    rows = list_items(quiz_id, phase)
    expected = _stream_expected_total(phase)
    engine_status = ""
    if phase == PHASE_QUIZ:
        try:
            import main as eng

            sessions = eng.load_sessions()
            gen = sessions.get(quiz_id + ":quiz-gen") or {}
            if isinstance(gen, dict):
                engine_status = str(gen.get("status") or "")
        except Exception:
            engine_status = ""
    ready_rows = [
        row
        for row in rows
        if row.get("status") == ITEM_STATUS_PRONTO and int(row.get("slot", -1)) > after
    ]
    ready_rows.sort(key=lambda row: int(row["slot"]))
    items_out = [
        {
            "slot": int(row["slot"]),
            "status": row["status"],
            "ready": True,
            "used_fallback": row.get("used_fallback"),
            "content": _public_content(phase, row.get("content")),
        }
        for row in ready_rows
    ]
    if expected is not None:
        ready_count = sum(
            1
            for row in rows
            if row.get("status") == ITEM_STATUS_PRONTO and 0 <= int(row.get("slot", -1)) < expected
        )
    else:
        ready_count = sum(1 for row in rows if row.get("status") == ITEM_STATUS_PRONTO)
    stream_status = _stream_terminal_status(rows, expected=expected, engine_status=engine_status)
    pending = stream_status == "running"
    next_cursor = max((int(row["slot"]) for row in ready_rows), default=after)
    return {
        "phase": phase,
        "status": stream_status,
        "expectedTotal": expected,
        "readyCount": ready_count,
        "items": items_out,
        "nextCursor": next_cursor,
        "pending": pending,
        "terminal": stream_status in ("done", "partial", "failed"),
    }


def phase_all_ready(quiz_id: str, phase: str, expected_slots: int) -> bool:
    items = list_items(quiz_id, phase)
    if len(items) < expected_slots:
        return False
    return all(item.get("status") == ITEM_STATUS_PRONTO for item in items if int(item.get("slot", -1)) < expected_slots)


def _generate_one_slot(
    quiz_id: str,
    phase: str,
    slot: int,
    generator: Callable[[str, int], tuple[Any, str]],
    *,
    max_attempts: int | None = None,
) -> bool:
    attempts_limit = max_attempts if max_attempts is not None else _max_slot_attempts()
    item = next((row for row in list_items(quiz_id, phase) if int(row["slot"]) == slot), None)
    if item and item.get("status") == ITEM_STATUS_PRONTO:
        return True
    for _ in range(attempts_limit):
        if not claim_item(quiz_id, phase, slot):
            refreshed = next((row for row in list_items(quiz_id, phase) if int(row["slot"]) == slot), None)
            if refreshed and refreshed.get("status") == ITEM_STATUS_PRONTO:
                return True
            time.sleep(0.2)
            continue
        started = time.perf_counter()
        try:
            token = None
            try:
                from llm_context import reset_llm_context, set_llm_context

                request_started_perf = 0.0
                if phase in (PHASE_QUIZ, PHASE_DEBUG):
                    try:
                        import main as eng

                        meta = eng.load_sessions().get(quiz_id + ":meta") or {}
                        timer_key = (
                            "quiz_request_started_perf"
                            if phase == PHASE_QUIZ
                            else "debug_prefetch_started_perf"
                        )
                        request_started_perf = float(meta.get(timer_key) or 0.0)
                    except Exception:
                        request_started_perf = 0.0
                token = set_llm_context(
                    session_id=quiz_id,
                    phase=phase,
                    slot=slot,
                    request_started_perf=request_started_perf,
                )
            except Exception:
                token = None
            try:
                content, prompt_version = generator(quiz_id, slot)
            finally:
                if token is not None:
                    try:
                        from llm_context import reset_llm_context

                        reset_llm_context(token)
                    except Exception:
                        pass
            mark_item_ready(quiz_id, phase, slot, content, prompt_version=prompt_version)
            if phase == PHASE_DEBUG:
                topic = str(content.get("topic") or "") if isinstance(content, dict) else ""
                logger.info(
                    "debug_item_cached quiz_id=%s slot=%s topic=%s used_fallback=0 ms=%s",
                    quiz_id,
                    slot + 1,
                    topic,
                    int((time.perf_counter() - started) * 1000),
                )
                print(
                    f"[debug-cache] desafio {slot + 1} salvo no cache quiz_id={quiz_id}",
                    flush=True,
                )
            logger.info(
                "item_ready quiz_id=%s phase=%s slot=%s ms=%s",
                quiz_id,
                phase,
                slot,
                int((time.perf_counter() - started) * 1000),
            )
            if phase == PHASE_QUIZ:
                try:
                    from items_ensure import on_quiz_slot_ready

                    on_quiz_slot_ready(quiz_id)
                except Exception as sync_error:
                    logger.warning(
                        "quiz_slot_sync_failed quiz_id=%s slot=%s error=%s",
                        quiz_id,
                        slot,
                        str(sync_error)[:120],
                    )
            return True
        except Exception as exc:
            error = str(exc) or "falha"
            mark_item_failed(quiz_id, phase, slot, error)
            if phase == PHASE_LAB_BRIEF:
                logger.exception(
                    "lab_brief_generation_exception quiz_id=%s slot=%s attempt=%s",
                    quiz_id,
                    slot,
                    int((item or {}).get("attempts") or 0),
                )
            logger.warning(
                "item_failed quiz_id=%s phase=%s slot=%s error=%s ms=%s",
                quiz_id,
                phase,
                slot,
                error[:120],
                int((time.perf_counter() - started) * 1000),
            )
    return False


def force_fallback_pending_slots(
    quiz_id: str,
    phase: str,
    slot_count: int,
    fallback: Callable[[str, int], Any],
    *,
    reason: str = "deadline",
) -> int:
    applied = 0
    for slot in range(slot_count):
        item = next((row for row in list_items(quiz_id, phase) if int(row["slot"]) == slot), None)
        if item and item.get("status") == ITEM_STATUS_PRONTO:
            continue
        claimed = claim_item(quiz_id, phase, slot)
        fb = fallback(quiz_id, slot)
        mark_item_ready(
            quiz_id,
            phase,
            slot,
            fb,
            used_fallback=True,
            prompt_version="deadline-fallback",
            force=not claimed,
        )
        logger.warning(
            "item_deadline_fallback quiz_id=%s phase=%s slot=%s reason=%s",
            quiz_id,
            phase,
            slot,
            reason[:80],
        )
        if phase == PHASE_QUIZ:
            try:
                from items_ensure import on_quiz_slot_ready

                on_quiz_slot_ready(quiz_id)
            except Exception:
                pass
        applied += 1
    return applied


def ensure_items(
    quiz_id: str,
    phase: str,
    slot_count: int,
    generator: Callable[[str, int], tuple[Any, str]],
    *,
    sources: list[str | None] | None = None,
    max_concurrency: int = 2,
    slot_max_attempts: int | None = None,
    fallback: Callable[[str, int], Any] | None = None,
    deadline_at: float | None = None,
) -> bool:
    quiz_id = str(quiz_id or "")
    if not quiz_id or slot_count <= 0:
        return True
    ensure_item_rows(quiz_id, phase, slot_count, sources=sources)
    release_stale_generating(quiz_id)
    pending_slots = []
    for slot in range(slot_count):
        item = next((row for row in list_items(quiz_id, phase) if int(row["slot"]) == slot), None)
        if not item or item.get("status") != ITEM_STATUS_PRONTO:
            pending_slots.append(slot)
    if not pending_slots:
        return True

    def run_slot(slot: int) -> bool:
        try:
            from phase_deadline import deadline_exceeded

            if deadline_exceeded(deadline_at) and fallback:
                item = next((row for row in list_items(quiz_id, phase) if int(row["slot"]) == slot), None)
                if item and item.get("status") == ITEM_STATUS_PRONTO:
                    return True
                claimed = claim_item(quiz_id, phase, slot)
                fb = fallback(quiz_id, slot)
                mark_item_ready(
                    quiz_id,
                    phase,
                    slot,
                    fb,
                    used_fallback=True,
                    prompt_version="deadline-fallback",
                    force=not claimed,
                )
                if phase == PHASE_DEBUG:
                    topic = str(fb.get("topic") or "") if isinstance(fb, dict) else ""
                    logger.info(
                        "debug_item_cached quiz_id=%s slot=%s topic=%s used_fallback=1 reason=deadline",
                        quiz_id,
                        slot + 1,
                        topic,
                    )
                    print(
                        f"[debug-cache] desafio {slot + 1} salvo via fallback por deadline quiz_id={quiz_id}",
                        flush=True,
                    )
                if phase == PHASE_QUIZ:
                    try:
                        from items_ensure import on_quiz_slot_ready

                        on_quiz_slot_ready(quiz_id)
                    except Exception:
                        pass
                return True
        except Exception:
            pass
        ok = _generate_one_slot(
            quiz_id,
            phase,
            slot,
            generator,
            max_attempts=slot_max_attempts,
        )
        if ok:
            return True
        if fallback:
            item = next((row for row in list_items(quiz_id, phase) if int(row["slot"]) == slot), None)
            if item and item.get("status") != ITEM_STATUS_PRONTO:
                claimed = claim_item(quiz_id, phase, slot)
                if not claimed and item.get("status") == ITEM_STATUS_GERANDO:
                    release_stale_generating(quiz_id)
                    claimed = claim_item(quiz_id, phase, slot)
                if claimed or item.get("status") in (ITEM_STATUS_FALHOU, ITEM_STATUS_PENDENTE, ITEM_STATUS_GERANDO):
                    fb = fallback(quiz_id, slot)
                    mark_item_ready(
                        quiz_id,
                        phase,
                        slot,
                        fb,
                        used_fallback=True,
                        prompt_version="fallback",
                        force=not claimed,
                    )
                    if phase == PHASE_DEBUG:
                        topic = str(fb.get("topic") or "") if isinstance(fb, dict) else ""
                        logger.info(
                            "debug_item_cached quiz_id=%s slot=%s topic=%s used_fallback=1 reason=generation_failed",
                            quiz_id,
                            slot + 1,
                            topic,
                        )
                        print(
                            f"[debug-cache] desafio {slot + 1} salvo via fallback após falha da LLM quiz_id={quiz_id}",
                            flush=True,
                        )
                    logger.info(
                        "item_fallback quiz_id=%s phase=%s slot=%s attempts=%s",
                        quiz_id,
                        phase,
                        slot,
                        int(item.get("attempts") or 0),
                    )
                    if phase == PHASE_LAB_BRIEF:
                        print(
                            f"[lab-cache] usando desafio de fallback quiz_id={quiz_id} slot={slot + 1} "
                            f"tentativas_llm={int(item.get('attempts') or 0)} editor_vazio=1",
                            flush=True,
                        )
                    if phase == PHASE_QUIZ:
                        try:
                            from items_ensure import on_quiz_slot_ready

                            on_quiz_slot_ready(quiz_id)
                        except Exception:
                            pass
                    return True
        return _generate_one_slot(
            quiz_id,
            phase,
            slot,
            generator,
            max_attempts=slot_max_attempts,
        )

    workers = min(max_concurrency, len(pending_slots))
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="ensure-items") as executor:
        futures = [executor.submit(run_slot, slot) for slot in pending_slots]
        results = [future.result() for future in as_completed(futures)]
    if fallback and deadline_at is not None:
        try:
            from phase_deadline import deadline_exceeded

            if deadline_exceeded(deadline_at) or not phase_all_ready(quiz_id, phase, slot_count):
                force_fallback_pending_slots(quiz_id, phase, slot_count, fallback, reason="phase_deadline")
        except Exception:
            pass
    return phase_all_ready(quiz_id, phase, slot_count)
