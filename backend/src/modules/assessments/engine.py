"""Importa o motor da prova sem spawn de processo."""

import sys
from pathlib import Path

ASSESSMENT_ROOT = Path(__file__).resolve().parents[3] / "assessment"
if str(ASSESSMENT_ROOT) not in sys.path:
    sys.path.insert(0, str(ASSESSMENT_ROOT))

from main import (  # noqa: E402
    EARLY_PREFETCH_ENABLED,
    QUIZ_QUESTION_COUNT,
    abandon_exam,
    load_sessions,
    run_debug,
    run_debug_check,
    run_defense,
    run_draft,
    run_fixes,
    run_generation,
    run_grade,
    run_prefetch,
    run_progress,
    run_project,
    run_project_chat,
    run_project_save,
    run_quiz,
    run_score,
    run_terminal,
    schedule_consolidation_pipeline,
    run_post_defense_scoring,
    run_phase_enter,
    schedule_stage_pipeline,
)
from runner import run_code, run_files  # noqa: E402

WAIT_DAYS = 30

TRACK_ALIAS = {
    "ai": "ai-engineer",
    "ai-engineer": "ai-engineer",
    "fullstack": "fullstack",
    "data": "data",
}


def catalog_slug(area: str) -> str:
    if area in ("ai-engineer", "ai"):
        return "ai"
    return area


def exam_slug(area: str) -> str:
    return TRACK_ALIAS.get(area, area)


def with_user(payload: dict, user_id: str) -> dict:
    body = dict(payload or {})
    body["userId"] = user_id
    if "area" in body:
        body["area"] = exam_slug(str(body.get("area") or ""))
    return body


def snapshot_session(quiz_id: str) -> dict:
    sessions = load_sessions()
    out: dict = {}
    for key, value in sessions.items():
        if str(key) == quiz_id or str(key).startswith(f"{quiz_id}:"):
            out[key] = value
    questions = out.get(quiz_id)
    if isinstance(questions, list):
        out[quiz_id] = [
            {field: item[field] for field in item if field != "correct"} if isinstance(item, dict) else item
            for item in questions
        ]
    return out
