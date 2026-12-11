"""Pipeline incremental: defesa por etapa, avaliação e consolidação final."""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger(__name__)

PIPELINE_STAGES = ("quiz", "debug", "lab")
STAGE_SOURCE = {"quiz": "Quiz", "debug": "Debug", "lab": "Laboratório"}
STAGE_SLOT_OFFSET = {"quiz": 0, "debug": 2, "lab": 4}
STAGE_SLOT_COUNT = {"quiz": 2, "debug": 2, "lab": 2}
CONSOLIDATION_JOB = "consolidacao"
_DEFENSE_EVAL_THREADS: dict[str, set[threading.Thread]] = {}
_DEFENSE_EVAL_GUARD = threading.Lock()


def _eng():
    import main as eng

    return eng


def _pipeline_key(quiz_id: str) -> str:
    return quiz_id + ":pipeline"


def _stage_eval_key(quiz_id: str) -> str:
    return quiz_id + ":stage-eval"


def _defense_eval_key(quiz_id: str) -> str:
    return quiz_id + ":defense-eval"


def _ensure_pipeline(sessions: dict, quiz_id: str) -> dict:
    key = _pipeline_key(quiz_id)
    pipeline = sessions.get(key)
    if not isinstance(pipeline, dict):
        now = int(time.time())
        pipeline = {"cancelled": False, "jobs": {}, "updated_at": now}
        sessions[key] = pipeline
    if not isinstance(pipeline.get("jobs"), dict):
        pipeline["jobs"] = {}
    return pipeline


def pipeline_should_stop(quiz_id: str) -> bool:
    eng = _eng()
    if eng._prefetch_should_stop(quiz_id):
        return True
    sessions = eng.load_sessions()
    pipeline = sessions.get(_pipeline_key(quiz_id)) or {}
    return bool(pipeline.get("cancelled"))


def cancel_pipeline(quiz_id: str) -> None:
    eng = _eng()
    eng._cancel_prefetch(quiz_id)
    with eng._quiz_lock(quiz_id):
        sessions = eng.load_sessions()
        if not isinstance(sessions.get(quiz_id + ":meta"), dict):
            return
        pipeline = _ensure_pipeline(sessions, quiz_id)
        pipeline["cancelled"] = True
        sessions[_pipeline_key(quiz_id)] = pipeline
        eng.save_sessions(sessions, quiz_id)


def _job_entry(pipeline: dict, job_key: str) -> dict:
    jobs = pipeline.setdefault("jobs", {})
    entry = jobs.get(job_key)
    if not isinstance(entry, dict):
        entry = {"status": "pending", "attempts": 0, "error": "", "updated_at": 0, "content": None}
        jobs[job_key] = entry
    return entry


def _claim_job(quiz_id: str, job_key: str, *, allow_retry_failed: bool = False) -> bool:
    if pipeline_should_stop(quiz_id):
        return False
    eng = _eng()
    with eng._quiz_lock(quiz_id):
        sessions = eng.load_sessions()
        pipeline = _ensure_pipeline(sessions, quiz_id)
        entry = _job_entry(pipeline, job_key)
        status = entry.get("status")
        if status == "ready":
            return False
        if status == "generating":
            return False
        if status == "failed" and not allow_retry_failed:
            return False
        entry["status"] = "generating"
        entry["updated_at"] = int(time.time())
        sessions[_pipeline_key(quiz_id)] = pipeline
        eng.save_sessions(sessions, quiz_id)
        return True


def _finish_job(quiz_id: str, job_key: str, *, content=None, error: str = "") -> None:
    eng = _eng()
    with eng._quiz_lock(quiz_id):
        sessions = eng.load_sessions()
        pipeline = _ensure_pipeline(sessions, quiz_id)
        entry = _job_entry(pipeline, job_key)
        entry["attempts"] = int(entry.get("attempts") or 0) + 1
        entry["updated_at"] = int(time.time())
        if error:
            if entry["attempts"] >= eng.PREFETCH_MAX_ATTEMPTS:
                entry["status"] = "failed"
            else:
                entry["status"] = "pending"
            entry["error"] = error[:240]
        else:
            entry["status"] = "ready"
            entry["error"] = ""
            if content is not None:
                entry["content"] = content
        sessions[_pipeline_key(quiz_id)] = pipeline
        eng.save_sessions(sessions, quiz_id)


def pipeline_jobs_status(sessions: dict, quiz_id: str) -> dict:
    pipeline = sessions.get(_pipeline_key(quiz_id)) or {}
    jobs = pipeline.get("jobs") if isinstance(pipeline.get("jobs"), dict) else {}
    out: dict[str, dict[str, str]] = {}
    for stage in PIPELINE_STAGES:
        out[stage] = {
            "perguntas_defesa": str((jobs.get(f"{stage}:perguntas_defesa") or {}).get("status") or "pending"),
            "avaliacao": str((jobs.get(f"{stage}:avaliacao") or {}).get("status") or "pending"),
        }
    defense_ready = all(
        out[stage]["perguntas_defesa"] == "ready" for stage in PIPELINE_STAGES
    )
    out["defense_ready"] = defense_ready
    out["consolidacao"] = str((jobs.get(CONSOLIDATION_JOB) or {}).get("status") or "pending")
    return out


def merge_defense_into_brief(sessions: dict, quiz_id: str) -> list:
    eng = _eng()
    merged: list = [None] * eng.DEFENSE_COUNT
    try:
        from items import ITEM_STATUS_PRONTO, PHASE_DEFENSE, list_items, uses_item_store

        if uses_item_store(quiz_id):
            for row in list_items(quiz_id, PHASE_DEFENSE):
                if row.get("status") == ITEM_STATUS_PRONTO and isinstance(row.get("content"), dict):
                    merged[int(row["slot"])] = row["content"]
    except Exception:
        pass
    pipeline = sessions.get(_pipeline_key(quiz_id)) or {}
    jobs = pipeline.get("jobs") if isinstance(pipeline.get("jobs"), dict) else {}
    for stage in PIPELINE_STAGES:
        job = jobs.get(f"{stage}:perguntas_defesa") or {}
        if job.get("status") != "ready":
            continue
        chunk = job.get("content")
        if not isinstance(chunk, list):
            continue
        offset = STAGE_SLOT_OFFSET[stage]
        for index, item in enumerate(chunk[: STAGE_SLOT_COUNT[stage]]):
            if isinstance(item, dict):
                merged[offset + index] = item
    brief = sessions.get(quiz_id + ":project-brief") or {}
    legacy = brief.get("defense")
    if isinstance(legacy, list):
        for index, item in enumerate(legacy[: eng.DEFENSE_COUNT]):
            if merged[index] is None and isinstance(item, dict):
                merged[index] = item
    ready = [item for item in merged if isinstance(item, dict)]
    if len(ready) == eng.DEFENSE_COUNT:
        brief["defense"] = merged
        brief["defense_slots"] = merged
        sessions[quiz_id + ":project-brief"] = brief
    elif any(isinstance(item, dict) for item in merged):
        brief["defense_slots"] = merged
        sessions[quiz_id + ":project-brief"] = brief
    return ready


def defense_status_for_view(sessions: dict, quiz_id: str) -> dict:
    jobs = pipeline_jobs_status(sessions, quiz_id)
    out = {
        "quiz": jobs["quiz"]["perguntas_defesa"],
        "debug": jobs["debug"]["perguntas_defesa"],
        "lab": jobs["lab"]["perguntas_defesa"],
        "ready": bool(jobs.get("defense_ready")),
    }
    try:
        from items import ITEM_STATUS_PRONTO, PHASE_DEFENSE, list_items, uses_item_store

        eng = _eng()
        if uses_item_store(quiz_id):
            rows = {
                int(row["slot"]): row for row in list_items(quiz_id, PHASE_DEFENSE) if int(row.get("slot", -1)) >= 0
            }

            def _stage_ready(offset: int, count: int) -> bool:
                return all(
                    rows.get(slot, {}).get("status") == ITEM_STATUS_PRONTO for slot in range(offset, offset + count)
                )

            if _stage_ready(STAGE_SLOT_OFFSET["quiz"], STAGE_SLOT_COUNT["quiz"]):
                out["quiz"] = "ready"
            if _stage_ready(STAGE_SLOT_OFFSET["debug"], STAGE_SLOT_COUNT["debug"]):
                out["debug"] = "ready"
            if _stage_ready(STAGE_SLOT_OFFSET["lab"], STAGE_SLOT_COUNT["lab"]):
                out["lab"] = "ready"
            if len([row for row in rows.values() if row.get("status") == ITEM_STATUS_PRONTO]) >= eng.DEFENSE_COUNT:
                out["ready"] = True
    except Exception:
        pass
    return out


def _prior_asks(sessions: dict, quiz_id: str, stage: str) -> list[str]:
    pipeline = sessions.get(_pipeline_key(quiz_id)) or {}
    jobs = pipeline.get("jobs") if isinstance(pipeline.get("jobs"), dict) else {}
    asks: list[str] = []
    order = ("quiz", "debug", "lab")
    for item in order:
        if item == stage:
            break
        job = jobs.get(f"{item}:perguntas_defesa") or {}
        chunk = job.get("content") if job.get("status") == "ready" else None
        if isinstance(chunk, list):
            for question in chunk:
                if isinstance(question, dict):
                    asks.append(str(question.get("ask") or ""))
    return [item for item in asks if item.strip()]


def _run_defense_job(quiz_id: str, stage: str, *, allow_retry_failed: bool = False) -> None:
    job_key = f"{stage}:perguntas_defesa"
    if not _claim_job(quiz_id, job_key, allow_retry_failed=allow_retry_failed):
        return
    eng = _eng()
    started = time.perf_counter()
    try:
        from items import ITEM_STATUS_PRONTO, PHASE_DEFENSE, list_items, uses_item_store
        from items_ensure import USE_ASSESSMENT_ITEMS, ensure_defense_slots

        if USE_ASSESSMENT_ITEMS or uses_item_store(quiz_id):
            from items_ensure import _force_defense_fallback_slot, merge_defense_items_to_brief

            slot_start = STAGE_SLOT_OFFSET[stage]
            count = STAGE_SLOT_COUNT[stage]
            ensure_defense_slots(quiz_id, slot_start, count)
            rows = list_items(quiz_id, PHASE_DEFENSE)
            questions = []
            for slot in range(slot_start, slot_start + count):
                row = next((item for item in rows if int(item["slot"]) == slot), None)
                if not row or row.get("status") != ITEM_STATUS_PRONTO:
                    _force_defense_fallback_slot(quiz_id, slot)
                    row = next((item for item in list_items(quiz_id, PHASE_DEFENSE) if int(item["slot"]) == slot), None)
                if not row or row.get("status") != ITEM_STATUS_PRONTO:
                    raise RuntimeError("defesa incompleta")
                questions.append(row.get("content"))
            merge_defense_items_to_brief(quiz_id)
            if pipeline_should_stop(quiz_id):
                raise RuntimeError("cancelled")
            _finish_job(quiz_id, job_key, content=questions)
            with eng._quiz_lock(quiz_id):
                sessions = eng.load_sessions()
                merge_defense_into_brief(sessions, quiz_id)
                eng.save_sessions(sessions, quiz_id)
            logger.info(
                "pipeline_ready quiz_id=%s job=%s ms=%s via=items",
                quiz_id,
                job_key,
                int((time.perf_counter() - started) * 1000),
            )
            return
        if pipeline_should_stop(quiz_id):
            raise RuntimeError("cancelled")
        sessions = eng.load_sessions()
        meta = sessions.get(quiz_id + ":meta") or {}
        brief = sessions.get(quiz_id + ":project-brief") or {}
        files = brief.get("files") or []
        if stage == "lab" and not files:
            project = sessions.get(quiz_id + ":project") or {}
            files = project.get("files") or []
        prior = _prior_asks(sessions, quiz_id, stage)
        questions, tokens = eng._defense_questions_for_stage(
            sessions,
            quiz_id,
            meta,
            files,
            stage=STAGE_SOURCE[stage],
            slot_offset=STAGE_SLOT_OFFSET[stage],
            count=STAGE_SLOT_COUNT[stage],
            prior_asks=prior,
        )
        if pipeline_should_stop(quiz_id):
            raise RuntimeError("cancelled")
        _finish_job(quiz_id, job_key, content=questions)
        with eng._quiz_lock(quiz_id):
            sessions = eng.load_sessions()
            merge_defense_into_brief(sessions, quiz_id)
            eng.save_sessions(sessions, quiz_id)
        logger.info(
            "pipeline_ready quiz_id=%s job=%s ms=%s tokens=%s",
            quiz_id,
            job_key,
            int((time.perf_counter() - started) * 1000),
            int(tokens or 0),
        )
    except Exception as exc:
        error = str(exc) or "falha na geração"
        _finish_job(quiz_id, job_key, error=error)
        logger.warning(
            "pipeline_failed quiz_id=%s job=%s ms=%s tokens=0 error=%s",
            quiz_id,
            job_key,
            int((time.perf_counter() - started) * 1000),
            error[:120],
        )


def _run_stage_eval_job(quiz_id: str, stage: str) -> None:
    job_key = f"{stage}:avaliacao"
    if not _claim_job(quiz_id, job_key):
        return
    eng = _eng()
    started = time.perf_counter()
    try:
        from items import ITEM_STATUS_PRONTO, list_items, uses_item_store
        from items_ensure import STAGE_RESULT_SLOT, USE_ASSESSMENT_ITEMS, ensure_result_eval_slots

        if USE_ASSESSMENT_ITEMS or uses_item_store(quiz_id):
            slot = STAGE_RESULT_SLOT.get(stage)
            if slot is None:
                raise RuntimeError("etapa inválida")
            ensure_result_eval_slots(quiz_id, [slot])
            row = next((item for item in list_items(quiz_id, "result_eval") if int(item["slot"]) == slot), None)
            if not row or row.get("status") != ITEM_STATUS_PRONTO:
                raise RuntimeError("avaliação incompleta")
            result = row.get("content") if isinstance(row.get("content"), dict) else {}
            _finish_job(quiz_id, job_key, content=result)
            logger.info(
                "pipeline_ready quiz_id=%s job=%s ms=%s via=items",
                quiz_id,
                job_key,
                int((time.perf_counter() - started) * 1000),
            )
            return
        if pipeline_should_stop(quiz_id):
            raise RuntimeError("cancelled")
        sessions = eng.load_sessions()
        eng._EVAL_LOCAL.strict = True
        try:
            result = eng._evaluate_stage(sessions, quiz_id, stage)
        finally:
            eng._EVAL_LOCAL.strict = False
        tokens = eng._pop_eval_tokens()
        with eng._quiz_lock(quiz_id):
            sessions = eng.load_sessions()
            stage_eval = sessions.get(_stage_eval_key(quiz_id)) or {}
            if not isinstance(stage_eval, dict):
                stage_eval = {}
            stage_eval[stage] = result
            sessions[_stage_eval_key(quiz_id)] = stage_eval
            eng.save_sessions(sessions, quiz_id)
        _finish_job(quiz_id, job_key, content=result)
        logger.info(
            "pipeline_ready quiz_id=%s job=%s ms=%s tokens=%s",
            quiz_id,
            job_key,
            int((time.perf_counter() - started) * 1000),
            tokens,
        )
    except Exception as exc:
        error = str(exc) or "falha na avaliação"
        _finish_job(quiz_id, job_key, error=error)
        logger.warning(
            "pipeline_failed quiz_id=%s job=%s ms=%s tokens=0 error=%s",
            quiz_id,
            job_key,
            int((time.perf_counter() - started) * 1000),
            error[:120],
        )


def _run_consolidation_job(quiz_id: str) -> None:
    if not _claim_job(quiz_id, CONSOLIDATION_JOB):
        return
    started = time.perf_counter()
    try:
        from items import ITEM_STATUS_PRONTO, list_items, uses_item_store
        from items import PHASE_RESULT_EVAL, RESULT_SLOT_CONSOLIDATE
        from items_ensure import USE_ASSESSMENT_ITEMS, ensure_result_consolidate

        if USE_ASSESSMENT_ITEMS or uses_item_store(quiz_id):
            ensure_result_consolidate(quiz_id)
            row = next(
                (
                    item
                    for item in list_items(quiz_id, PHASE_RESULT_EVAL)
                    if int(item["slot"]) == RESULT_SLOT_CONSOLIDATE
                ),
                None,
            )
            if not row or row.get("status") != ITEM_STATUS_PRONTO:
                raise RuntimeError("consolidação incompleta")
            payload = row.get("content") if isinstance(row.get("content"), dict) else {}
            tokens = 0
            _finish_job(quiz_id, CONSOLIDATION_JOB, content=payload)
            logger.info(
                "pipeline_ready quiz_id=%s job=consolidacao ms=%s via=items tokens=%s",
                quiz_id,
                int((time.perf_counter() - started) * 1000),
                tokens,
            )
            return
        if pipeline_should_stop(quiz_id):
            raise RuntimeError("cancelled")
        eng = _eng()
        sessions = eng.load_sessions()
        payload = eng._consolidate_final(sessions, quiz_id)
        tokens = eng._pop_eval_tokens()
        _finish_job(quiz_id, CONSOLIDATION_JOB, content=payload)
        logger.info(
            "pipeline_ready quiz_id=%s job=consolidacao ms=%s tokens=%s",
            quiz_id,
            int((time.perf_counter() - started) * 1000),
            tokens,
        )
    except Exception as exc:
        error = str(exc) or "falha na consolidação"
        _finish_job(quiz_id, CONSOLIDATION_JOB, error=error)
        logger.warning(
            "pipeline_failed quiz_id=%s job=consolidacao ms=%s tokens=0 error=%s",
            quiz_id,
            int((time.perf_counter() - started) * 1000),
            error[:120],
        )


def _pipeline_worker(quiz_id: str, job_key: str, *, allow_retry_failed: bool = False) -> None:
    eng = _eng()
    for _attempt in range(eng.PREFETCH_MAX_ATTEMPTS):
        if pipeline_should_stop(quiz_id):
            return
        if job_key.endswith(":perguntas_defesa"):
            stage = job_key.split(":", 1)[0]
            if stage in STAGE_SLOT_OFFSET:
                _run_defense_job(quiz_id, stage, allow_retry_failed=allow_retry_failed)
        elif job_key.endswith(":avaliacao"):
            stage = job_key.split(":", 1)[0]
            if stage in STAGE_SLOT_OFFSET:
                _run_stage_eval_job(quiz_id, stage)
        elif job_key == CONSOLIDATION_JOB:
            _run_consolidation_job(quiz_id)
            return
        allow_retry_failed = False
        sessions = eng.load_sessions()
        entry = (sessions.get(_pipeline_key(quiz_id)) or {}).get("jobs", {}).get(job_key, {})
        if entry.get("status") in ("ready", "failed", "generating"):
            return


def schedule_stage_pipeline(quiz_id: str, stage: str) -> None:
    quiz_id = str(quiz_id or "")
    stage = str(stage or "").lower()
    if not quiz_id or stage not in PIPELINE_STAGES:
        return
    eng = _eng()
    logger.info("pipeline_start quiz_id=%s job=%s", quiz_id, stage)
    with eng._quiz_lock(quiz_id):
        sessions = eng.load_sessions()
        _ensure_pipeline(sessions, quiz_id)
        eng.save_sessions(sessions, quiz_id)
    jobs = [f"{stage}:perguntas_defesa", f"{stage}:avaliacao"]
    with ThreadPoolExecutor(max_workers=2, thread_name_prefix="pipeline") as executor:
        futures = [executor.submit(_pipeline_worker, quiz_id, job) for job in jobs]
        for future in futures:
            try:
                future.result()
            except Exception as error:
                logger.warning("pipeline_worker_error quiz_id=%s error=%s", quiz_id, error)


def _pick_answer_text(pick: dict) -> str:
    return str(pick.get("text") or pick.get("option") or "").strip()


def _record_defense_eval(quiz_id: str, question_id: str, result: dict, answer: str) -> None:
    eng = _eng()
    with eng._quiz_lock(quiz_id):
        sessions = eng.load_sessions()
        defense_eval = sessions.get(_defense_eval_key(quiz_id)) or {}
        if not isinstance(defense_eval, dict):
            defense_eval = {}
        defense_eval[question_id] = {**result, "answer": answer}
        sessions[_defense_eval_key(quiz_id)] = defense_eval
        scores = [int(item.get("nota") or 0) for item in defense_eval.values() if isinstance(item, dict)]
        stage_eval = sessions.get(_stage_eval_key(quiz_id)) or {}
        if not isinstance(stage_eval, dict):
            stage_eval = {}
        if scores:
            stage_eval["defesa"] = {
                "nota": round(sum(scores) / len(scores)),
                "justificativa": str((stage_eval.get("defesa") or {}).get("justificativa") or ""),
                "partial": len(scores) < eng.DEFENSE_COUNT,
            }
        sessions[_stage_eval_key(quiz_id)] = stage_eval
        eng.save_sessions(sessions, quiz_id)


def schedule_defense_answer_eval(quiz_id: str, question_id: str, pick: dict) -> None:
    quiz_id = str(quiz_id or "")
    question_id = str(question_id or "")
    if not quiz_id or not question_id or not isinstance(pick, dict):
        return
    answer = _pick_answer_text(pick)
    if not answer:
        return
    eng = _eng()
    with eng._quiz_lock(quiz_id):
        sessions = eng.load_sessions()
        defense_eval = sessions.get(_defense_eval_key(quiz_id)) or {}
        existing = defense_eval.get(question_id) if isinstance(defense_eval, dict) else None
        if isinstance(existing, dict) and existing.get("answer") == answer:
            return

    def worker() -> None:
        started = time.perf_counter()
        try:
            if pipeline_should_stop(quiz_id):
                return
            sessions = eng.load_sessions()
            brief = sessions.get(quiz_id + ":project-brief") or {}
            questions = {
                str(item.get("id")): item for item in eng._standard_defense_questions(brief) if isinstance(item, dict)
            }
            question = questions.get(question_id)
            if not question:
                return
            result = eng._evaluate_defense_answer(question, pick)
            _record_defense_eval(quiz_id, question_id, result, answer)
            logger.info(
                "pipeline_ready quiz_id=%s job=defesa:%s ms=%s",
                quiz_id,
                question_id,
                int((time.perf_counter() - started) * 1000),
            )
        except Exception as error:
            logger.warning("defense_answer_eval_failed quiz_id=%s q=%s error=%s", quiz_id, question_id, error)
        finally:
            current = threading.current_thread()
            with _DEFENSE_EVAL_GUARD:
                bucket = _DEFENSE_EVAL_THREADS.get(quiz_id)
                if bucket is not None:
                    bucket.discard(current)
                    if not bucket:
                        _DEFENSE_EVAL_THREADS.pop(quiz_id, None)

    thread = threading.Thread(target=worker, name="defense-eval", daemon=True)
    with _DEFENSE_EVAL_GUARD:
        _DEFENSE_EVAL_THREADS.setdefault(quiz_id, set()).add(thread)
    thread.start()


def ensure_defense_answers_evaluated(quiz_id: str, *, wait_seconds: float = 10.0) -> None:
    """Aguarda threads em voo e garante avaliação das respostas da defesa."""
    quiz_id = str(quiz_id or "")
    if not quiz_id:
        return
    eng = _eng()
    sessions = eng.load_sessions()
    if not pipeline_has_artifacts(sessions, quiz_id):
        return
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        with _DEFENSE_EVAL_GUARD:
            threads = list(_DEFENSE_EVAL_THREADS.get(quiz_id) or ())
        if not threads:
            break
        remaining = max(0.05, deadline - time.time())
        threads[0].join(timeout=min(0.4, remaining))

    sessions = eng.load_sessions()
    brief = sessions.get(quiz_id + ":project-brief") or {}
    questions = {
        str(item.get("id")): item for item in eng._standard_defense_questions(brief) if isinstance(item, dict)
    }
    picks = sessions.get(quiz_id + ":defense") or brief.get("defense_picks") or []
    picks = eng._standard_defense_picks(brief, picks)
    defense_eval = sessions.get(_defense_eval_key(quiz_id)) or {}
    if not isinstance(defense_eval, dict):
        defense_eval = {}

    missing: list[tuple[str, dict, dict, str]] = []
    for pick in picks:
        if not isinstance(pick, dict):
            continue
        qid = str(pick.get("id") or "")
        answer = _pick_answer_text(pick)
        question = questions.get(qid)
        if not qid or not answer or not question:
            continue
        existing = defense_eval.get(qid)
        if isinstance(existing, dict) and existing.get("answer") == answer:
            continue
        missing.append((qid, question, pick, answer))

    for qid, question, pick, answer in missing:
        result = eng._evaluate_defense_answer(question, pick)
        _record_defense_eval(quiz_id, qid, result, answer)

    with eng._quiz_lock(quiz_id):
        sessions = eng.load_sessions()
        eng._finalize_defesa_stage_eval(sessions, quiz_id)
        eng.save_sessions(sessions, quiz_id)


def schedule_consolidation_pipeline(quiz_id: str) -> None:
    """Dispara avaliação pendente das etapas/defesa e consolidação final após entrega da defesa."""
    quiz_id = str(quiz_id or "")
    if not quiz_id or pipeline_should_stop(quiz_id):
        return
    eng = _eng()
    sessions = eng.load_sessions()
    if not pipeline_has_artifacts(sessions, quiz_id):
        return
    logger.info("pipeline_start quiz_id=%s job=consolidacao", quiz_id)
    ensure_pipeline_jobs(quiz_id)
    ensure_defense_answers_evaluated(quiz_id)
    _pipeline_worker(quiz_id, CONSOLIDATION_JOB)


def wait_consolidation_if_generating(quiz_id: str, *, wait_seconds: float = 20.0) -> None:
    """Aguarda a consolidação em voo terminar para evitar chamada LLM duplicada no score."""
    quiz_id = str(quiz_id or "")
    if not quiz_id:
        return
    eng = _eng()
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        if pipeline_should_stop(quiz_id):
            return
        sessions = eng.load_sessions()
        pipeline = sessions.get(_pipeline_key(quiz_id)) or {}
        jobs = pipeline.get("jobs") if isinstance(pipeline.get("jobs"), dict) else {}
        status = str((jobs.get(CONSOLIDATION_JOB) or {}).get("status") or "pending")
        if status != "generating":
            return
        time.sleep(0.3)


def ensure_defense_ready_sync(quiz_id: str, *, retry_failed: bool = True) -> None:
    """Fallback síncrono caso algum job de perguntas da defesa tenha falhado."""
    quiz_id = str(quiz_id or "")
    if not quiz_id or pipeline_should_stop(quiz_id) or not retry_failed:
        return
    eng = _eng()
    sessions = eng.load_sessions()
    if not pipeline_has_artifacts(sessions, quiz_id):
        return
    brief = sessions.get(quiz_id + ":project-brief") or {}
    if len(eng._standard_defense_questions(brief)) >= eng.DEFENSE_COUNT:
        return
    jobs = pipeline_jobs_status(sessions, quiz_id)
    if jobs.get("defense_ready"):
        return
    for stage in PIPELINE_STAGES:
        if jobs[stage]["perguntas_defesa"] != "failed":
            continue
        try:
            from items import uses_item_store
            from items_ensure import USE_ASSESSMENT_ITEMS, ensure_defense_slots

            if USE_ASSESSMENT_ITEMS or uses_item_store(quiz_id):
                ensure_defense_slots(
                    quiz_id,
                    STAGE_SLOT_OFFSET[stage],
                    STAGE_SLOT_COUNT[stage],
                )
            _run_defense_job(quiz_id, stage, allow_retry_failed=True)
            continue
        except Exception:
            pass
        _run_defense_job(quiz_id, stage, allow_retry_failed=True)


def ensure_pipeline_jobs(quiz_id: str, *, wait_seconds: float = 12.0) -> None:
    """Dispara jobs pendentes e aguarda curto antes do score."""
    eng = _eng()
    sessions = eng.load_sessions()
    if not isinstance(sessions.get(_pipeline_key(quiz_id)), dict):
        return
    brief = sessions.get(quiz_id + ":project-brief") or {}
    defense_complete = len(eng._standard_defense_questions(brief)) >= eng.DEFENSE_COUNT
    jobs = pipeline_jobs_status(sessions, quiz_id)
    pending = []
    for stage in PIPELINE_STAGES:
        kinds = ("avaliacao",) if defense_complete else ("perguntas_defesa", "avaliacao")
        for kind in kinds:
            if jobs[stage][kind] in ("pending",):
                pending.append(f"{stage}:{kind}")
    for job in pending:
        _pipeline_worker(quiz_id, job)
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        sessions = eng.load_sessions()
        jobs = pipeline_jobs_status(sessions, quiz_id)
        brief = sessions.get(quiz_id + ":project-brief") or {}
        defense_done = len(eng._standard_defense_questions(brief)) >= eng.DEFENSE_COUNT or bool(jobs.get("defense_ready"))
        evals_done = all(jobs[stage]["avaliacao"] in ("ready", "failed") for stage in PIPELINE_STAGES)
        if defense_done and evals_done:
            break
        time.sleep(0.4)


def pipeline_has_artifacts(sessions: dict, quiz_id: str) -> bool:
    return isinstance(sessions.get(_pipeline_key(quiz_id)), dict)


def build_reviews_from_stage_eval(sessions: dict, quiz_id: str) -> dict:
    stage_eval = sessions.get(_stage_eval_key(quiz_id)) or {}
    if not isinstance(stage_eval, dict):
        return {}
    reviews = {}
    for key in ("debug", "lab", "defesa"):
        item = stage_eval.get(key)
        if isinstance(item, dict):
            reviews[key] = {
                "score": item.get("nota"),
                "justification": item.get("justificativa") or "",
            }
    return reviews
