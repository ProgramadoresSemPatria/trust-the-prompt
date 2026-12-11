"""Orquestração ensure_items por fase (imports tardios de main)."""

from __future__ import annotations

import logging
import os
import threading

from item_fallbacks import debug_fallback_task, quiz_fallback_question
from items import (
    ITEM_STATUS_FALHOU,
    ITEM_STATUS_GERANDO,
    ITEM_STATUS_PENDENTE,
    ITEM_STATUS_PRONTO,
    PHASE_QUIZ,
    PHASE_DEBUG,
    PHASE_DEFENSE,
    PHASE_LAB_BRIEF,
    PHASE_RESULT_EVAL,
    RESULT_SLOT_CONSOLIDATE,
    RESULT_SLOT_DEBUG,
    RESULT_SLOT_DEFESA,
    RESULT_SLOT_LAB,
    RESULT_SLOT_QUIZ,
    ensure_item_rows,
    ensure_items,
    list_items,
    phase_all_ready,
)

logger = logging.getLogger(__name__)
_DEBUG_PREFETCH_LOCK = threading.Lock()
_DEBUG_PREFETCH_RUNNING: set[str] = set()
_FIRST_QUIZ_QUESTION_READY_LOCK = threading.Lock()
_FIRST_QUIZ_QUESTION_READY: set[str] = set()
_QUIZ_ALL_QUESTIONS_READY_LOCK = threading.Lock()
_QUIZ_ALL_QUESTIONS_READY: set[str] = set()
_QUIZ_ENSURE_RUNNING_LOCK = threading.Lock()
_QUIZ_ENSURE_RUNNING: set[str] = set()
_QUIZ_RECOVERY_QUEUED: set[str] = set()

USE_ASSESSMENT_ITEMS = os.environ.get("USE_ASSESSMENT_ITEMS", "true").lower() not in ("0", "false", "no")
USE_QUIZ_STREAMING = os.environ.get("USE_QUIZ_STREAMING", "true").lower() not in ("0", "false", "no")


def effective_quiz_streaming() -> bool:
    from phase_deadline import fast_assessment_enabled

    if fast_assessment_enabled():
        return False
    return USE_QUIZ_STREAMING


def _phase_deadline_at() -> float | None:
    from phase_deadline import phase_deadline_at

    return phase_deadline_at()


def _fast_max_concurrency(default: int) -> int:
    from phase_deadline import fast_assessment_enabled

    return min(5, default + 2) if fast_assessment_enabled() else default

# Lotes 2+2+1 (slots 0–1, 2–3, 4)
QUIZ_SLOT_BATCH = {0: 0, 1: 0, 2: 1, 3: 1, 4: 2}


def _quiz_batch_label(slot: int) -> str:
    batch = QUIZ_SLOT_BATCH.get(int(slot), int(slot) // 2)
    return f"{batch + 1}/3"


def _set_quiz_gen_status(quiz_id: str, status: str, **extra) -> None:
    eng = _eng()
    sessions = eng.load_sessions()
    row = sessions.get(quiz_id + ":quiz-gen")
    if not isinstance(row, dict):
        row = {}
    row.update({"status": status, **extra})
    row["updated_at"] = int(__import__("time").time())
    sessions[quiz_id + ":quiz-gen"] = row
    eng.save_sessions(sessions, quiz_id)


def on_quiz_slot_ready(quiz_id: str) -> None:
    eng = _eng()
    ready = sum(
        1
        for row in list_items(quiz_id, PHASE_QUIZ)
        if row.get("status") == ITEM_STATUS_PRONTO and int(row.get("slot", -1)) < eng.QUIZ_QUESTION_COUNT
    )
    _set_quiz_gen_status(
        quiz_id,
        "running" if ready < eng.QUIZ_QUESTION_COUNT else "done",
        expected=int(eng.QUIZ_QUESTION_COUNT),
        ready=int(ready),
    )
    _apply_quiz_items_to_session(quiz_id)
    first_item = next(
        (
            row
            for row in list_items(quiz_id, PHASE_QUIZ)
            if int(row.get("slot", -1)) == 0 and row.get("status") == ITEM_STATUS_PRONTO
        ),
        None,
    )
    if first_item:
        with _FIRST_QUIZ_QUESTION_READY_LOCK:
            should_log_first_ready = quiz_id not in _FIRST_QUIZ_QUESTION_READY
            if should_log_first_ready:
                _FIRST_QUIZ_QUESTION_READY.add(quiz_id)
        if should_log_first_ready:
            try:
                meta = eng.load_sessions().get(quiz_id + ":meta") or {}
                request_started = float(meta.get("quiz_request_started_perf") or 0.0)
                elapsed_ms = int((__import__("time").perf_counter() - request_started) * 1000) if request_started > 0 else -1
            except Exception:
                elapsed_ms = -1
            logger.info(
                "quiz_first_question_backend_ready quiz_id=%s elapsed_since_click_ms=%s item_status=%s",
                quiz_id,
                elapsed_ms,
                first_item.get("status"),
            )
            print(
                f"[quiz-timing] primeira pergunta pronta no backend quiz_id={quiz_id} ms_desde_clique={elapsed_ms}",
                flush=True,
            )
    if ready >= eng.QUIZ_QUESTION_COUNT:
        with _QUIZ_ALL_QUESTIONS_READY_LOCK:
            should_start_debug = quiz_id not in _QUIZ_ALL_QUESTIONS_READY
            if should_start_debug:
                _QUIZ_ALL_QUESTIONS_READY.add(quiz_id)
        if should_start_debug:
            try:
                meta = eng.load_sessions().get(quiz_id + ":meta") or {}
                request_started = float(meta.get("quiz_request_started_perf") or 0.0)
                elapsed_since_click_ms = (
                    int((__import__("time").perf_counter() - request_started) * 1000)
                    if request_started > 0
                    else -1
                )
            except Exception:
                elapsed_since_click_ms = -1
            logger.info(
                "quiz_all_questions_ready quiz_id=%s ready=%s elapsed_since_click_ms=%s action=debug_prefetch",
                quiz_id,
                ready,
                elapsed_since_click_ms,
            )
            print(
                f"[debug-prefetch] quiz completo {ready}/{eng.QUIZ_QUESTION_COUNT} ms_desde_clique={elapsed_since_click_ms}; iniciando geração do debug agora quiz_id={quiz_id}",
                flush=True,
            )
            schedule_prepare_debug(quiz_id, trigger="quiz_all_questions_ready")


def _force_quiz_fallback_slot(quiz_id: str, slot: int, reason: str = "") -> bool:
    eng = _eng()
    try:
        fb = quiz_fallback_question(quiz_id, slot)
        _, err = eng._validated_quiz_item(fb, fb["characteristic"])
        if err:
            logger.error(
                "quiz_fallback_invalid quiz_id=%s slot=%s batch=%s error=%s",
                quiz_id,
                slot,
                _quiz_batch_label(slot),
                err,
            )
            return False
    except Exception as exc:
        logger.error(
            "quiz_fallback_build_failed quiz_id=%s slot=%s batch=%s error=%s",
            quiz_id,
            slot,
            _quiz_batch_label(slot),
            str(exc)[:160],
        )
        return False
    from items import mark_item_ready

    mark_item_ready(
        quiz_id,
        PHASE_QUIZ,
        slot,
        fb,
        used_fallback=True,
        prompt_version="quiz-fallback-v1",
        force=True,
    )
    logger.warning(
        "quiz_fallback_applied quiz_id=%s slot=%s batch=%s reason=%s",
        quiz_id,
        slot,
        _quiz_batch_label(slot),
        (reason or "slot incompleto")[:160],
    )
    on_quiz_slot_ready(quiz_id)
    return True


def _finalize_quiz_slots(quiz_id: str) -> bool:
    eng = _eng()
    ok = True
    for slot in range(eng.QUIZ_QUESTION_COUNT):
        row = next((r for r in list_items(quiz_id, PHASE_QUIZ) if int(r["slot"]) == slot), None)
        if row and row.get("status") == ITEM_STATUS_PRONTO:
            continue
        status = str((row or {}).get("status") or "ausente")
        attempts = int((row or {}).get("attempts") or 0)
        last_error = str((row or {}).get("last_error") or "")
        if status == ITEM_STATUS_GERANDO:
            from items import release_stale_generating

            release_stale_generating(quiz_id)
            row = next((r for r in list_items(quiz_id, PHASE_QUIZ) if int(r["slot"]) == slot), None)
            if row and row.get("status") == ITEM_STATUS_PRONTO:
                continue
        if not _force_quiz_fallback_slot(
            quiz_id,
            slot,
            reason=f"status={status} attempts={attempts} last_error={last_error}",
        ):
            ok = False
    return ok and phase_all_ready(quiz_id, PHASE_QUIZ, eng.QUIZ_QUESTION_COUNT)


def _eng():
    import main as eng

    return eng


def _apply_debug_items_to_session(quiz_id: str) -> bool:
    eng = _eng()
    items = sorted(list_items(quiz_id, PHASE_DEBUG), key=lambda row: int(row["slot"]))
    if len(items) < eng.DEBUG_CHALLENGE_COUNT:
        return False
    tasks = []
    for slot in range(eng.DEBUG_CHALLENGE_COUNT):
        item = next((row for row in items if int(row["slot"]) == slot), None)
        if not item or item.get("status") != ITEM_STATUS_PRONTO or not isinstance(item.get("content"), dict):
            return False
        task = dict(item["content"])
        task["id"] = task.get("id") or f"d{slot + 1}"
        tasks.append(task)
    sessions = eng.load_sessions()
    sessions[quiz_id + ":debug"] = tasks
    eng._sync_stage_status(sessions, quiz_id, "debug", "ready")
    eng.save_sessions(sessions, quiz_id)
    logger.info("debug_items_cached quiz_id=%s count=%s source=assessment_items", quiz_id, len(tasks))
    print(
        f"[debug-cache] dois desafios prontos e salvos no cache do quiz quiz_id={quiz_id}",
        flush=True,
    )
    return True


def _debug_generator(quiz_id: str, slot: int) -> tuple[dict, str]:
    eng = _eng()
    return eng._build_debug_one_slot(quiz_id, slot), "debug-v2"


def _debug_fallback(quiz_id: str, slot: int) -> dict:
    eng = _eng()
    sessions = eng.load_sessions()
    meta = sessions.get(quiz_id + ":meta") or {}
    state = sessions.get(quiz_id + ":state") or {}
    languages = [str(item) for item in (state.get("languages") or meta.get("languages") or []) if item]
    lang = languages[slot % len(languages)] if languages else "python"
    task = debug_fallback_task(quiz_id, slot, lang)
    task["id"] = f"d{slot + 1}"
    return task


def ensure_debug_items(quiz_id: str) -> bool:
    if not USE_ASSESSMENT_ITEMS:
        return False
    eng = _eng()
    ensure_item_rows(quiz_id, PHASE_DEBUG, eng.DEBUG_CHALLENGE_COUNT)
    ok = ensure_items(
        quiz_id,
        PHASE_DEBUG,
        eng.DEBUG_CHALLENGE_COUNT,
        _debug_generator,
        max_concurrency=eng.DEBUG_CHALLENGE_COUNT,
        slot_max_attempts=1,
        fallback=_debug_fallback,
        deadline_at=_phase_deadline_at(),
    )
    if ok:
        return _apply_debug_items_to_session(quiz_id)
    return False


def _apply_lab_brief_to_session(quiz_id: str) -> bool:
    eng = _eng()
    items = list_items(quiz_id, PHASE_LAB_BRIEF)
    item = next((row for row in items if int(row.get("slot", -1)) == 0), None)
    if not item or item.get("status") != ITEM_STATUS_PRONTO or not isinstance(item.get("content"), dict):
        return False
    project = item["content"]
    if not project.get("brief"):
        return False
    sessions = eng.load_sessions()
    sessions[quiz_id + ":project-brief"] = project
    eng._sync_stage_status(sessions, quiz_id, "lab", "ready")
    eng.save_sessions(sessions, quiz_id)
    logger.info(
        "lab_brief_cached quiz_id=%s source=assessment_items examples=%s pieces=%s tests=%s",
        quiz_id,
        len(project.get("examples") or []),
        len(project.get("pieces") or []),
        len(project.get("tests") or []),
    )
    print(
        f"[lab-cache] desafio salvo no cache quiz_id={quiz_id} exemplos={len(project.get('examples') or [])} "
        f"editor_vazio={int(not any(str(row.get('code') or '').strip() for row in project.get('files') or [] if isinstance(row, dict)))}",
        flush=True,
    )
    return True


def _lab_brief_generator(quiz_id: str, _slot: int) -> tuple[dict, str]:
    eng = _eng()
    sessions = eng.load_sessions()
    meta = sessions.get(quiz_id + ":meta") or {}
    project, error = eng._build_lab_project(sessions, quiz_id, meta)
    if error or not project:
        raise RuntimeError(error or "lab não gerado")
    return project, "lab-v1"


def ensure_lab_brief_items(quiz_id: str) -> bool:
    if not USE_ASSESSMENT_ITEMS:
        return False
    ensure_item_rows(quiz_id, PHASE_LAB_BRIEF, 1)
    from item_fallbacks import lab_fallback_brief

    ok = ensure_items(
        quiz_id,
        PHASE_LAB_BRIEF,
        1,
        _lab_brief_generator,
        max_concurrency=1,
        fallback=lambda q, s: lab_fallback_brief(q, s),
        deadline_at=_phase_deadline_at(),
    )
    if ok:
        return _apply_lab_brief_to_session(quiz_id)
    return False


def _defense_sources_for_slots() -> list[str | None]:
    eng = _eng()
    slots = eng._defense_slots()
    return slots


def _defense_generator(quiz_id: str, slot: int) -> tuple[dict, str]:
    eng = _eng()
    sessions = eng.load_sessions()
    meta = sessions.get(quiz_id + ":meta") or {}
    brief = sessions.get(quiz_id + ":project-brief") or {}
    files = brief.get("files") or (sessions.get(quiz_id + ":project") or {}).get("files") or []
    slots = eng._defense_slots()
    if slot < 0 or slot >= len(slots):
        raise RuntimeError("slot defesa inválido")
    source = slots[slot]
    prior = []
    for row in list_items(quiz_id, PHASE_DEFENSE):
        if int(row.get("slot", -1)) < slot and row.get("status") == ITEM_STATUS_PRONTO:
            content = row.get("content") or {}
            if isinstance(content, dict) and content.get("ask"):
                prior.append(str(content.get("ask")))
    stored, _tokens = eng._defense_questions_for_stage(
        sessions,
        quiz_id,
        meta,
        files,
        stage=source,
        slot_offset=slot,
        count=1,
        prior_asks=prior,
    )
    if not stored:
        raise RuntimeError("defesa não gerada")
    return stored[0], "defense-v1"


def _defense_fallback(quiz_id: str, slot: int) -> dict:
    eng = _eng()
    sessions = eng.load_sessions()
    meta = sessions.get(quiz_id + ":meta") or {}
    brief = sessions.get(quiz_id + ":project-brief") or {}
    files = brief.get("files") or []
    slots = eng._defense_slots()
    source = slots[slot]
    used_kinds: set[str] = set()
    item = eng._fallback_defense_question(sessions, quiz_id, files, slot, source, used_kinds)
    return eng._store_defense_question(item, slot, sessions, quiz_id, files)


def _defense_slot_ready(quiz_id: str, slot: int) -> bool:
    item = next((row for row in list_items(quiz_id, PHASE_DEFENSE) if int(row["slot"]) == slot), None)
    return bool(item and item.get("status") == ITEM_STATUS_PRONTO and isinstance(item.get("content"), dict))


def merge_defense_items_to_brief(quiz_id: str) -> bool:
    eng = _eng()
    rows = sorted(list_items(quiz_id, PHASE_DEFENSE), key=lambda row: int(row["slot"]))
    if not rows:
        return False
    with eng._quiz_lock(quiz_id):
        sessions = eng.load_sessions()
        brief = sessions.get(quiz_id + ":project-brief") or {}
        merged: list = [None] * eng.DEFENSE_COUNT
        legacy = brief.get("defense") or brief.get("defense_slots") or []
        for index, item in enumerate(legacy[: eng.DEFENSE_COUNT]):
            if isinstance(item, dict):
                merged[index] = item
        for row in rows:
            slot = int(row["slot"])
            if row.get("status") == ITEM_STATUS_PRONTO and isinstance(row.get("content"), dict):
                merged[slot] = row["content"]
        ready = [item for item in merged if isinstance(item, dict)]
        if len(ready) == eng.DEFENSE_COUNT:
            brief["defense"] = merged
        if ready:
            brief["defense_slots"] = merged
            sessions[quiz_id + ":project-brief"] = brief
            eng.save_sessions(sessions, quiz_id)
    return len(ready) == eng.DEFENSE_COUNT


def _force_defense_fallback_slot(quiz_id: str, slot: int) -> bool:
    import time

    if _defense_slot_ready(quiz_id, slot):
        return True
    from items import claim_item, mark_item_ready, release_stale_generating

    release_stale_generating(quiz_id)
    for _ in range(12):
        if _defense_slot_ready(quiz_id, slot):
            return True
        item = next((row for row in list_items(quiz_id, PHASE_DEFENSE) if int(row["slot"]) == slot), None)
        status = str((item or {}).get("status") or "")
        if status == ITEM_STATUS_GERANDO:
            time.sleep(0.5)
            continue
        claimed = claim_item(quiz_id, PHASE_DEFENSE, slot)
        if claimed or status in (ITEM_STATUS_PENDENTE, ITEM_STATUS_FALHOU):
            fb = _defense_fallback(quiz_id, slot)
            mark_item_ready(
                quiz_id,
                PHASE_DEFENSE,
                slot,
                fb,
                used_fallback=True,
                prompt_version="fallback",
                force=not claimed,
            )
            return _defense_slot_ready(quiz_id, slot)
        time.sleep(0.25)
    fb = _defense_fallback(quiz_id, slot)
    mark_item_ready(
        quiz_id,
        PHASE_DEFENSE,
        slot,
        fb,
        used_fallback=True,
        prompt_version="fallback",
        force=True,
    )
    return _defense_slot_ready(quiz_id, slot)


def ensure_defense_slots(quiz_id: str, slot_start: int, slot_count: int) -> bool:
    if not USE_ASSESSMENT_ITEMS:
        return False
    eng = _eng()
    sources = _defense_sources_for_slots()
    ensure_item_rows(
        quiz_id,
        PHASE_DEFENSE,
        eng.DEFENSE_COUNT,
        sources=[sources[i] if i < len(sources) else None for i in range(eng.DEFENSE_COUNT)],
    )
    from items import MAX_SLOT_ATTEMPTS, _generate_one_slot, claim_item

    ok = True
    def generate_slot(slot: int) -> bool:
        return _generate_one_slot(quiz_id, PHASE_DEFENSE, slot, _defense_generator)

    # Slots are independent after their stage's prior questions are known. Generate
    # the two questions in a stage together so the user doesn't pay two model RTTs.
    from concurrent.futures import ThreadPoolExecutor

    slots = list(range(slot_start, slot_start + slot_count))
    with ThreadPoolExecutor(max_workers=min(2, max(1, len(slots))), thread_name_prefix="defense-items") as executor:
        results = dict(zip(slots, executor.map(generate_slot, slots)))

    for slot in slots:
        if not results.get(slot):
            item = next((r for r in list_items(quiz_id, PHASE_DEFENSE) if int(r["slot"]) == slot), None)
            if item and int(item.get("attempts") or 0) >= MAX_SLOT_ATTEMPTS:
                if claim_item(quiz_id, PHASE_DEFENSE, slot):
                    from items import mark_item_ready

                    fb = _defense_fallback(quiz_id, slot)
                    mark_item_ready(quiz_id, PHASE_DEFENSE, slot, fb, used_fallback=True, prompt_version="fallback")
                else:
                    ok = False
            else:
                ok = _generate_one_slot(quiz_id, PHASE_DEFENSE, slot, _defense_generator) or ok
        ready = next((r for r in list_items(quiz_id, PHASE_DEFENSE) if int(r["slot"]) == slot), None)
        if not ready or ready.get("status") != ITEM_STATUS_PRONTO:
            ok = False
    for slot in range(slot_start, slot_start + slot_count):
        if not _defense_slot_ready(quiz_id, slot):
            _force_defense_fallback_slot(quiz_id, slot)
    merge_defense_items_to_brief(quiz_id)
    return all(_defense_slot_ready(quiz_id, slot) for slot in range(slot_start, slot_start + slot_count))


def ensure_defense_quiz_items(quiz_id: str) -> bool:
    eng = _eng()
    return ensure_defense_slots(quiz_id, 0, eng.DEFENSE_SOURCE_COUNTS["Quiz"])


def ensure_defense_debug_items(quiz_id: str) -> bool:
    eng = _eng()
    return ensure_defense_slots(quiz_id, eng.DEFENSE_SOURCE_COUNTS["Quiz"], eng.DEFENSE_SOURCE_COUNTS["Debug"])


def ensure_defense_lab_items(quiz_id: str) -> bool:
    eng = _eng()
    start = eng.DEFENSE_SOURCE_COUNTS["Quiz"] + eng.DEFENSE_SOURCE_COUNTS["Debug"]
    return ensure_defense_slots(quiz_id, start, eng.DEFENSE_SOURCE_COUNTS["Laboratório"])


def _result_eval_generator(quiz_id: str, slot: int) -> tuple[dict, str]:
    eng = _eng()
    sessions = eng.load_sessions()
    stage_map = {
        RESULT_SLOT_QUIZ: "quiz",
        RESULT_SLOT_DEBUG: "debug",
        RESULT_SLOT_LAB: "lab",
        RESULT_SLOT_DEFESA: "defesa",
    }
    if slot == RESULT_SLOT_CONSOLIDATE:
        payload = eng._consolidate_final(sessions, quiz_id)
        return payload, "consolidate-v1"
    stage = stage_map.get(slot)
    if not stage:
        raise RuntimeError("slot result inválido")
    if stage == "defesa":
        eng._finalize_defesa_stage_eval(sessions, quiz_id)
        sessions = eng.load_sessions()
        stage_eval = sessions.get(quiz_id + ":stage-eval") or {}
        item = stage_eval.get("defesa") or {"nota": 0, "justificativa": ""}
        return item, "result-eval-v1"
    result = eng._evaluate_stage(sessions, quiz_id, stage)
    stage_eval = sessions.get(quiz_id + ":stage-eval") or {}
    if not isinstance(stage_eval, dict):
        stage_eval = {}
    stage_eval[stage] = result
    sessions[quiz_id + ":stage-eval"] = stage_eval
    eng.save_sessions(sessions, quiz_id)
    return result, "result-eval-v1"


def _result_item_ready(quiz_id: str, slot: int) -> bool:
    item = next((row for row in list_items(quiz_id, PHASE_RESULT_EVAL) if int(row["slot"]) == slot), None)
    return bool(item and item.get("status") == ITEM_STATUS_PRONTO)


def ensure_result_eval_slots(quiz_id: str, slots: list[int]) -> bool:
    if not USE_ASSESSMENT_ITEMS:
        return False
    ensure_item_rows(quiz_id, PHASE_RESULT_EVAL, RESULT_SLOT_CONSOLIDATE + 1)
    from items import _generate_one_slot

    ok = True
    for slot in slots:
        if _result_item_ready(quiz_id, slot):
            continue
        ok = _generate_one_slot(quiz_id, PHASE_RESULT_EVAL, slot, _result_eval_generator) and ok
    return ok


def ensure_result_eval_slot(quiz_id: str, slot: int) -> bool:
    return ensure_result_eval_slots(quiz_id, [slot])


def ensure_result_consolidate(quiz_id: str) -> bool:
    if not USE_ASSESSMENT_ITEMS:
        return False
    required = (
        RESULT_SLOT_QUIZ,
        RESULT_SLOT_DEBUG,
        RESULT_SLOT_LAB,
        RESULT_SLOT_DEFESA,
    )
    for slot in required:
        if not _result_item_ready(quiz_id, slot):
            return False
    if _result_item_ready(quiz_id, RESULT_SLOT_CONSOLIDATE):
        return True
    from items import _generate_one_slot

    return _generate_one_slot(quiz_id, PHASE_RESULT_EVAL, RESULT_SLOT_CONSOLIDATE, _result_eval_generator)


def finish_score_if_ready(quiz_id: str, *, force: bool = False) -> dict | str | None:
    """Retorna score dict, 'preparing', ou None se fluxo legado."""
    from items import uses_item_store

    if not USE_ASSESSMENT_ITEMS and not uses_item_store(quiz_id):
        return None
    eng = _eng()
    sessions = eng.load_sessions()
    stored = sessions.get(quiz_id + ":score")
    if isinstance(stored, dict) and stored.get("areas"):
        return stored
    if force:
        ensure_result_eval_slots(quiz_id, [RESULT_SLOT_DEFESA])
        ensure_result_consolidate(quiz_id)
    item = next(
        (row for row in list_items(quiz_id, PHASE_RESULT_EVAL) if int(row["slot"]) == RESULT_SLOT_CONSOLIDATE),
        None,
    )
    if not item or item.get("status") != ITEM_STATUS_PRONTO:
        pending = list_items(quiz_id, PHASE_RESULT_EVAL)
        if pending and any(row.get("status") in ("gerando", "pendente", "falhou") for row in pending):
            return "preparing"
        return "preparing"
    data = item.get("content")
    if not isinstance(data, dict):
        return "preparing"
    picks = sessions.get(quiz_id + ":defense") or []
    log = sessions.get(quiz_id + ":terminal") or sessions.get(quiz_id + ":log") or []
    from stage_pipeline import build_reviews_from_stage_eval

    metrics = eng._score_metrics(sessions, quiz_id, picks, log)
    reviews_override = build_reviews_from_stage_eval(sessions, quiz_id)
    score = eng._assemble_score_payload(sessions, quiz_id, data, metrics, reviews_override=reviews_override)
    sessions[quiz_id + ":score"] = score
    eng.save_sessions(sessions, quiz_id)
    return score


STAGE_RESULT_SLOT = {"quiz": RESULT_SLOT_QUIZ, "debug": RESULT_SLOT_DEBUG, "lab": RESULT_SLOT_LAB}


def _apply_quiz_items_to_session(quiz_id: str) -> list[dict]:
    eng = _eng()
    items = sorted(list_items(quiz_id, PHASE_QUIZ), key=lambda row: int(row["slot"]))
    questions = []
    for slot in range(eng.QUIZ_QUESTION_COUNT):
        item = next((row for row in items if int(row["slot"]) == slot), None)
        if not item or item.get("status") != ITEM_STATUS_PRONTO:
            continue
        if isinstance(item.get("content"), dict):
            questions.append(dict(item["content"]))
    if questions:
        sessions = eng.load_sessions()
        sessions[quiz_id] = questions
        eng.save_sessions(sessions, quiz_id)
    return questions


def _quiz_generator(quiz_id: str, slot: int) -> tuple[dict, str]:
    eng = _eng()
    started = __import__("time").perf_counter()
    batch = _quiz_batch_label(slot)
    row = next((r for r in list_items(quiz_id, PHASE_QUIZ) if int(r["slot"]) == slot), None)
    attempt_no = int((row or {}).get("attempts") or 0) + 1
    logger.info(
        "quiz_gen_start quiz_id=%s slot=%s batch=%s attempt=%s",
        quiz_id,
        slot,
        batch,
        attempt_no,
    )
    sessions = eng.load_sessions()
    plan = (sessions.get(quiz_id + ":meta") or {}).get("quiz_plan") or {}
    area = plan.get("area") or (sessions.get(quiz_id + ":meta") or {}).get("area")
    spec = eng.AREAS.get(area) or eng.AREAS["ai-engineer"]
    topic_plan = spec["topics"]
    if slot >= len(topic_plan):
        raise RuntimeError("slot quiz inválido")
    topic, query = topic_plan[slot]
    foci = plan.get("foci") or []
    focus = foci[slot] if slot < len(foci) and isinstance(foci[slot], dict) else {}
    context = "\n\n".join(plan.get("context_chunks") or [])[:8000]
    prior = []
    for row in list_items(quiz_id, PHASE_QUIZ):
        if int(row.get("slot", -1)) < slot and row.get("status") == ITEM_STATUS_PRONTO:
            c = row.get("content") or {}
            if isinstance(c, dict) and c.get("question"):
                prior.append(str(c.get("question")))
    avoid = "\n".join(f"- {p}" for p in prior if p)
    static = (
        "Gere UMA pergunta de quiz técnico. JSON "
        '{"questions":[{"id":"1","characteristic":"tema","question":"...","choices":["","","",""],"correct":0}]}. '
        "correct 0-3. Uma alternativa correta."
    )
    dynamic = (
        f"Slot {slot + 1}. Tema obrigatório: {topic}. Foco: {focus.get('focus', query)}. "
        f"Evite repetir:\n{avoid or '(nenhuma)'}\nContexto RAG:\n{context}"
    )
    data, _tokens = eng.ask_json(static + "\n\n" + dynamic, attempts=1, temperature=0.85)
    raw = data.get("questions") if isinstance(data, dict) else None
    if not isinstance(raw, list) or not raw or not isinstance(raw[0], dict):
        print(
            f"[quiz-llm] validação estrutural reprovada quiz_id={quiz_id} pergunta={slot + 1} resultado=parse_invalido",
            flush=True,
        )
        logger.warning(
            "quiz_gen_parse_failed quiz_id=%s slot=%s batch=%s attempt=%s ms=%s",
            quiz_id,
            slot,
            batch,
            attempt_no,
            int((__import__("time").perf_counter() - started) * 1000),
        )
        raise RuntimeError("quiz slot inválido")
    item = dict(raw[0])
    item["id"] = str(slot + 1)
    item["characteristic"] = topic
    q, err = eng._validated_quiz_item(item, topic)
    if not q:
        print(
            f"[quiz-llm] validação estrutural reprovada quiz_id={quiz_id} pergunta={slot + 1} motivo={(err or 'validação quiz')[:120]}",
            flush=True,
        )
        logger.warning(
            "quiz_gen_validation_failed quiz_id=%s slot=%s batch=%s attempt=%s reason=%s ms=%s",
            quiz_id,
            slot,
            batch,
            attempt_no,
            (err or "validação quiz")[:200],
            int((__import__("time").perf_counter() - started) * 1000),
        )
        raise RuntimeError(err or "validação quiz")
    correct = q["correct"]
    import random

    order = list(range(4))
    random.shuffle(order)
    q["choices"] = [q["choices"][i] for i in order]
    q["correct"] = order.index(correct)
    logger.info(
        "quiz_model_quality_check quiz_id=%s slot=%s result=valid check=structure topic=%s choice_count=%s",
        quiz_id,
        slot + 1,
        topic,
        len(q["choices"]),
    )
    print(
        f"[quiz-llm] validação estrutural aprovada quiz_id={quiz_id} pergunta={slot + 1} tema={topic} alternativas={len(q['choices'])} tokens={_tokens}",
        flush=True,
    )
    logger.info(
        "quiz_gen_ok quiz_id=%s slot=%s batch=%s attempt=%s ms=%s",
        quiz_id,
        slot,
        batch,
        attempt_no,
        int((__import__("time").perf_counter() - started) * 1000),
    )
    return q, "quiz-v1"


def _quiz_fallback_wrapper(quiz_id: str, slot: int) -> dict:
    return quiz_fallback_question(quiz_id, slot)


def ensure_quiz_items(quiz_id: str) -> bool:
    if not USE_ASSESSMENT_ITEMS:
        return False
    eng = _eng()
    from items import release_stale_generating

    release_stale_generating(quiz_id)
    _set_quiz_gen_status(quiz_id, "running", expected=int(eng.QUIZ_QUESTION_COUNT), ready=0)
    ensure_item_rows(quiz_id, PHASE_QUIZ, eng.QUIZ_QUESTION_COUNT)
    try:
        ensure_items(
            quiz_id,
            PHASE_QUIZ,
            eng.QUIZ_QUESTION_COUNT,
            _quiz_generator,
            max_concurrency=_fast_max_concurrency(2),
            fallback=_quiz_fallback_wrapper,
            deadline_at=_phase_deadline_at(),
        )
    except Exception as error:
        logger.exception(
            "ensure_quiz_items_error quiz_id=%s error=%s",
            quiz_id,
            str(error)[:200],
        )
    closed = _finalize_quiz_slots(quiz_id)
    _apply_quiz_items_to_session(quiz_id)
    ready = sum(
        1
        for row in list_items(quiz_id, PHASE_QUIZ)
        if row.get("status") == ITEM_STATUS_PRONTO and int(row.get("slot", -1)) < eng.QUIZ_QUESTION_COUNT
    )
    if closed and ready >= eng.QUIZ_QUESTION_COUNT:
        _set_quiz_gen_status(quiz_id, "done", expected=int(eng.QUIZ_QUESTION_COUNT), ready=int(ready))
    else:
        _set_quiz_gen_status(
            quiz_id,
            "partial" if ready else "failed",
            expected=int(eng.QUIZ_QUESTION_COUNT),
            ready=int(ready),
        )
        if not closed:
            logger.error(
                "ensure_quiz_items_incomplete quiz_id=%s ready=%s expected=%s",
                quiz_id,
                ready,
                eng.QUIZ_QUESTION_COUNT,
            )
            _finalize_quiz_slots(quiz_id)
            ready = sum(
                1
                for row in list_items(quiz_id, PHASE_QUIZ)
                if row.get("status") == ITEM_STATUS_PRONTO
            )
            _set_quiz_gen_status(
                quiz_id,
                "done" if ready >= eng.QUIZ_QUESTION_COUNT else "failed",
                expected=int(eng.QUIZ_QUESTION_COUNT),
                ready=int(ready),
            )
    return phase_all_ready(quiz_id, PHASE_QUIZ, eng.QUIZ_QUESTION_COUNT)


def schedule_ensure_quiz(quiz_id: str) -> None:
    quiz_id = str(quiz_id or "")
    if not quiz_id:
        return
    with _QUIZ_ENSURE_RUNNING_LOCK:
        if quiz_id in _QUIZ_ENSURE_RUNNING:
            return
        _QUIZ_ENSURE_RUNNING.add(quiz_id)
    try:
        ensure_quiz_items(quiz_id)
    except Exception as error:
        logger.exception("ensure_quiz_items_failed quiz_id=%s error=%s", quiz_id, str(error)[:200])
        _set_quiz_gen_status(quiz_id, "failed", error=str(error)[:200])
    finally:
        with _QUIZ_ENSURE_RUNNING_LOCK:
            _QUIZ_ENSURE_RUNNING.discard(quiz_id)


def schedule_recover_incomplete_quiz(quiz_id: str) -> bool:
    """Tenta uma única recuperação automática se o streaming terminou incompleto."""
    eng = _eng()
    quiz_id = str(quiz_id or "")
    if not quiz_id:
        return False
    with _QUIZ_ENSURE_RUNNING_LOCK:
        if quiz_id in _QUIZ_ENSURE_RUNNING or quiz_id in _QUIZ_RECOVERY_QUEUED:
            return False
        sessions = eng.load_sessions()
        gen = sessions.get(quiz_id + ":quiz-gen") or {}
        if not isinstance(gen, dict) or gen.get("status") not in ("partial", "failed"):
            return False
        ready = sum(
            1
            for row in list_items(quiz_id, PHASE_QUIZ)
            if row.get("status") == ITEM_STATUS_PRONTO
            and 0 <= int(row.get("slot", -1)) < eng.QUIZ_QUESTION_COUNT
        )
        if ready >= eng.QUIZ_QUESTION_COUNT or int(gen.get("recovery_attempts") or 0) >= 1:
            return False
        _QUIZ_RECOVERY_QUEUED.add(quiz_id)
        gen.update(
            {
                "status": "running",
                "ready": ready,
                "expected": int(eng.QUIZ_QUESTION_COUNT),
                "recovery_attempts": int(gen.get("recovery_attempts") or 0) + 1,
                "recovery_reason": f"partial_{ready}_of_{eng.QUIZ_QUESTION_COUNT}",
            }
        )
        sessions[quiz_id + ":quiz-gen"] = gen
        eng.save_sessions(sessions, quiz_id)
    try:
        from perf_cache import bump_generation_cache

        bump_generation_cache(quiz_id)
    except Exception:
        pass
    logger.warning(
        "quiz_recovery_started quiz_id=%s ready=%s expected=%s attempt=%s",
        quiz_id,
        ready,
        eng.QUIZ_QUESTION_COUNT,
        gen["recovery_attempts"],
    )
    def recover() -> None:
        try:
            with _QUIZ_ENSURE_RUNNING_LOCK:
                _QUIZ_RECOVERY_QUEUED.discard(quiz_id)
            schedule_ensure_quiz(quiz_id)
        finally:
            with _QUIZ_ENSURE_RUNNING_LOCK:
                _QUIZ_RECOVERY_QUEUED.discard(quiz_id)

    threading.Thread(
        target=recover,
        name=f"quiz-recover-{quiz_id[:6]}",
        daemon=True,
    ).start()
    return True


def _chain_prefetch_lab_enabled() -> bool:
    return os.environ.get("CHAIN_PREFETCH_LAB", "true").lower() not in ("0", "false", "no")


def run_prepare_on_phase_enter(quiz_id: str, phase: str) -> None:
    phase = str(phase or "").lower()
    if phase == "quiz":
        schedule_prepare_debug(quiz_id, trigger="phase_enter_quiz")
    elif phase == "debug":
        _prepare_lab_worker(quiz_id)
        from items import PHASE_LAB_OBJECTIVE, PHASE_LAB_CHANGE

        eng = _eng()
        ensure_item_rows(quiz_id, PHASE_LAB_OBJECTIVE, 1)
        ensure_item_rows(quiz_id, PHASE_LAB_CHANGE, 1)


def schedule_run_prepare_on_phase_enter(quiz_id: str, phase: str) -> None:
    quiz_id = str(quiz_id or "")
    phase = str(phase or "").lower()
    if not quiz_id or phase not in ("quiz", "debug", "lab"):
        return
    threading.Thread(
        target=run_prepare_on_phase_enter,
        args=(quiz_id, phase),
        name=f"phase-enter-{phase}-{quiz_id[:6]}",
        daemon=True,
    ).start()


def _prepare_debug_worker(quiz_id: str, *, force: bool = False) -> None:
    started = __import__("time").perf_counter()
    try:
        eng = _eng()
        result = eng._generate_debug_if_missing(quiz_id, force=force)
        ok = bool(result.get("ok"))
        logger.info(
            "debug_prefetch_finished quiz_id=%s ok=%s ms=%s",
            quiz_id,
            int(ok),
            int((__import__("time").perf_counter() - started) * 1000),
        )
        if not ok:
            logger.warning(
                "debug_prefetch_not_ready quiz_id=%s error=%s",
                quiz_id,
                str(result.get("error") or "unknown")[:160],
            )
        if ok and _chain_prefetch_lab_enabled():
            threading.Thread(
                target=_prepare_lab_worker,
                args=(quiz_id,),
                name=f"prefetch-lab-{quiz_id[:6]}",
                daemon=True,
            ).start()
    except Exception as error:
        logger.warning("ensure_debug_items_failed quiz_id=%s error=%s", quiz_id, error)
    finally:
        with _DEBUG_PREFETCH_LOCK:
            _DEBUG_PREFETCH_RUNNING.discard(quiz_id)


def _prepare_lab_worker(quiz_id: str) -> None:
    try:
        ensure_lab_brief_items(quiz_id)
    except Exception as error:
        logger.warning("ensure_lab_brief_failed quiz_id=%s error=%s", quiz_id, error)


def schedule_prepare_debug(
    quiz_id: str,
    *,
    trigger: str = "quiz_all_questions_ready",
    force: bool = False,
) -> None:
    quiz_id = str(quiz_id or "")
    if not quiz_id:
        return
    eng = _eng()
    sessions = eng.load_sessions()
    quiz_ready = len(eng._public_quiz_questions(quiz_id, sessions)) >= eng.QUIZ_QUESTION_COUNT
    if not quiz_ready:
        rows = list_items(quiz_id, PHASE_QUIZ)
        ready = sum(
            1
            for row in rows
            if row.get("status") == ITEM_STATUS_PRONTO
            and 0 <= int(row.get("slot", -1)) < eng.QUIZ_QUESTION_COUNT
        )
        logger.info(
            "debug_prefetch_deferred quiz_id=%s trigger=%s ready=%s expected=%s reason=quiz_incomplete",
            quiz_id,
            trigger,
            ready,
            eng.QUIZ_QUESTION_COUNT,
        )
        return
    with _DEBUG_PREFETCH_LOCK:
        if quiz_id in _DEBUG_PREFETCH_RUNNING:
            logger.info(
                "debug_prefetch_already_running quiz_id=%s trigger=%s",
                quiz_id,
                trigger,
            )
            print(
                f"[debug-prefetch] já em andamento quiz_id={quiz_id} trigger_duplicado={trigger}",
                flush=True,
            )
            return
        _DEBUG_PREFETCH_RUNNING.add(quiz_id)
    try:
        sessions = eng.load_sessions()
        if force:
            prefetch = eng._ensure_prefetch_record(sessions, quiz_id)
            if str((prefetch.get("debug") or {}).get("status") or "pending") == "failed":
                prefetch["debug"]["status"] = "pending"
                prefetch["debug"]["error"] = ""
                prefetch["debug"]["updated_at"] = int(__import__("time").time())
                sessions[quiz_id + ":prefetch"] = prefetch
                eng.save_sessions(sessions, quiz_id)
        meta = sessions.get(quiz_id + ":meta") or {}
        if not meta.get("debug_prefetch_started_perf"):
            meta["debug_prefetch_started_perf"] = __import__("time").perf_counter()
            sessions[quiz_id + ":meta"] = meta
            eng.save_sessions(sessions, quiz_id)
        request_started = float(meta.get("quiz_request_started_perf") or 0.0)
        elapsed_since_click_ms = (
            int((__import__("time").perf_counter() - request_started) * 1000)
            if request_started > 0
            else -1
        )
    except Exception:
        elapsed_since_click_ms = -1
    logger.info(
        "debug_prefetch_started quiz_id=%s trigger=%s elapsed_since_click_ms=%s",
        quiz_id,
        trigger,
        elapsed_since_click_ms,
    )
    print(
        f"[debug-prefetch] iniciando chamadas à LLM quiz_id={quiz_id} trigger={trigger} ms_desde_clique={elapsed_since_click_ms}",
        flush=True,
    )
    try:
        threading.Thread(
            target=_prepare_debug_worker,
            kwargs={"force": force},
            args=(quiz_id,),
            name=f"prefetch-debug-{quiz_id[:6]}",
            daemon=True,
        ).start()
    except Exception:
        with _DEBUG_PREFETCH_LOCK:
            _DEBUG_PREFETCH_RUNNING.discard(quiz_id)
        raise


def schedule_prepare_lab(quiz_id: str) -> None:
    threading.Thread(
        target=_prepare_lab_worker,
        args=(str(quiz_id),),
        name=f"prefetch-lab-{str(quiz_id)[:6]}",
        daemon=True,
    ).start()


def schedule_item_pipeline(quiz_id: str, stage: str) -> None:
    """Defesa + avaliação incremental por item (paralelo ao stage_pipeline legado)."""
    stage = str(stage or "").lower()
    try:
        if stage == "quiz":
            ensure_defense_quiz_items(quiz_id)
            ensure_result_eval_slots(quiz_id, [RESULT_SLOT_QUIZ])
        elif stage == "debug":
            ensure_defense_debug_items(quiz_id)
            ensure_result_eval_slots(quiz_id, [RESULT_SLOT_DEBUG])
        elif stage == "lab":
            ensure_defense_lab_items(quiz_id)
            ensure_result_eval_slots(quiz_id, [RESULT_SLOT_LAB])
    except Exception as error:
        logger.warning("schedule_item_pipeline_failed quiz_id=%s stage=%s error=%s", quiz_id, stage, error[:160])


def schedule_post_defense_items(quiz_id: str) -> None:
    try:
        ensure_result_eval_slots(quiz_id, [RESULT_SLOT_DEFESA])
        ensure_result_consolidate(quiz_id)
        finish_score_if_ready(quiz_id, force=True)
    except Exception as error:
        logger.warning("schedule_post_defense_items_failed quiz_id=%s error=%s", quiz_id, error[:160])
