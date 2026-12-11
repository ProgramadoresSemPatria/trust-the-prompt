"""Benchmark wall-clock e tokens LLM por fase de geração da prova (chamadas reais)."""

from __future__ import annotations

import os
import sys
import time
import threading
from collections import defaultdict
from dataclasses import dataclass, field

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ASSESSMENT = os.path.join(ROOT, "assessment")
os.chdir(ROOT)
sys.path.insert(0, ASSESSMENT)

import main as eng  # noqa: E402
from items import (  # noqa: E402
    ITEM_STATUS_PRONTO,
    PHASE_DEBUG,
    PHASE_DEFENSE,
    PHASE_LAB_BRIEF,
    PHASE_QUIZ,
    PHASE_RESULT_EVAL,
    list_items,
    phase_all_ready,
)
from items_ensure import (  # noqa: E402
    RESULT_SLOT_CONSOLIDATE,
    USE_ASSESSMENT_ITEMS,
    effective_quiz_streaming,
    ensure_defense_debug_items,
    ensure_defense_lab_items,
    ensure_defense_quiz_items,
    merge_defense_items_to_brief,
    run_prepare_on_phase_enter,
    schedule_post_defense_items,
)
from phase_deadline import fast_assessment_enabled, phase_deadline_seconds  # noqa: E402


@dataclass
class PhaseStats:
    wall_ms: int = 0
    llm_calls: int = 0
    tokens: int = 0
    llm_ms: int = 0


class Bench:
    def __init__(self) -> None:
        self.by_phase: dict[str, PhaseStats] = defaultdict(PhaseStats)
        self._tag = threading.local()
        self._orig_generate = eng._generate

    def set_tag(self, name: str) -> None:
        self._tag.name = name

    def clear_tag(self) -> None:
        self._tag.name = ""

    def install(self) -> None:
        bench = self

        def wrapped_generate(*args, **kwargs):
            from llm_context import get_llm_context

            t0 = time.perf_counter()
            text, tokens = bench._orig_generate(*args, **kwargs)
            ms = int((time.perf_counter() - t0) * 1000)
            ctx = get_llm_context()
            phase = ""
            if ctx and ctx.phase:
                phase = str(ctx.phase)
            elif getattr(bench._tag, "name", ""):
                phase = str(bench._tag.name)
            else:
                phase = "other"
            row = bench.by_phase[phase]
            row.llm_calls += 1
            row.tokens += int(tokens or 0)
            row.llm_ms += ms
            return text, tokens

        eng._generate = wrapped_generate
        eng._rate_ok = lambda *_a, **_k: True

    def run_phase(self, name: str, fn) -> None:
        self.set_tag(name)
        t0 = time.perf_counter()
        try:
            fn()
        finally:
            self.by_phase[name].wall_ms += int((time.perf_counter() - t0) * 1000)
            self.clear_tag()


def _wait_until(predicate, *, timeout_sec: float = 600, interval: float = 0.4) -> bool:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


def _seed_post_lab_session(quiz_id: str) -> None:
    sessions = eng.load_sessions()
    meta = sessions.get(quiz_id + ":meta") or {}
    questions = sessions.get(quiz_id) or []
    debug = sessions.get(quiz_id + ":debug") or []
    brief = sessions.get(quiz_id + ":project-brief") or {}
    answers = []
    for item in questions[: eng.QUIZ_QUESTION_COUNT]:
        if not isinstance(item, dict):
            continue
        answers.append({"id": str(item.get("id")), "choice": str(item.get("correct", 0))})
    sessions[quiz_id + ":state"] = {
        "languages": meta.get("languages") or ["Python"],
        "correct": len(answers),
        "total": eng.QUIZ_QUESTION_COUNT,
        "answers": answers,
    }
    passed = [str(t.get("id")) for t in debug if isinstance(t, dict) and t.get("id")]
    sessions[quiz_id + ":debug-passed"] = passed
    sessions[quiz_id + ":fixes"] = [
        {"id": str(t.get("id")), "code": str(t.get("code") or "pass")}
        for t in debug
        if isinstance(t, dict)
    ]
    merge_defense_items_to_brief(quiz_id)
    sessions = eng.load_sessions()
    brief = sessions.get(quiz_id + ":project-brief") or brief
    questions_def = eng._standard_defense_questions(brief)
    picks = []
    for q in questions_def:
        picks.append({"id": q.get("id"), "text": "Resposta de teste para benchmark."})
    sessions[quiz_id + ":defense"] = picks
    if isinstance(brief, dict):
        brief["defense_picks"] = picks
        brief["lab_passed"] = 1
        brief["lab_total"] = 3
        sessions[quiz_id + ":project-brief"] = brief
    eng.save_sessions(sessions, quiz_id)


def main() -> int:
    if not USE_ASSESSMENT_ITEMS:
        print("USE_ASSESSMENT_ITEMS=false — benchmark de itens não se aplica.")
        return 1

    bench = Bench()
    bench.install()

    user_id = f"bench-{int(time.time())}"
    body = {"area": "ai-engineer", "languages": ["Python"], "userId": user_id}

    print("=== Config ===")
    print(f"quiz_streaming={effective_quiz_streaming()}")
    print(f"fast_assessment={fast_assessment_enabled()}")
    print(f"phase_deadline_sec={phase_deadline_seconds()}")
    print(f"USE_HTTPX_LLM={getattr(eng, '_USE_HTTPX_LLM', '?')}")
    print()

    t_total = time.perf_counter()

    quiz_payload: dict = {}

    def start_quiz() -> None:
        nonlocal quiz_payload
        quiz_payload = eng.run_quiz(body)
        if quiz_payload.get("error"):
            raise RuntimeError(quiz_payload["error"])
        qid = str(quiz_payload["quizId"])
        ok = _wait_until(
            lambda: phase_all_ready(qid, PHASE_QUIZ, eng.QUIZ_QUESTION_COUNT),
            timeout_sec=900,
        )
        if not ok:
            ready = sum(
                1
                for r in list_items(qid, PHASE_QUIZ)
                if r.get("status") == ITEM_STATUS_PRONTO
            )
            raise RuntimeError(f"quiz timeout ready={ready}/{eng.QUIZ_QUESTION_COUNT}")

    bench.run_phase("quiz", start_quiz)
    quiz_id = str(quiz_payload["quizId"])

    def prep_debug_lab() -> None:
        run_prepare_on_phase_enter(quiz_id, "quiz")
        if not _wait_until(
            lambda: phase_all_ready(quiz_id, PHASE_DEBUG, eng.DEBUG_CHALLENGE_COUNT),
            timeout_sec=900,
        ):
            raise RuntimeError("debug timeout")
        if not _wait_until(lambda: phase_all_ready(quiz_id, PHASE_LAB_BRIEF, 1), timeout_sec=900):
            raise RuntimeError("lab timeout")

    bench.run_phase("debug+lab_prefetch", prep_debug_lab)

    def gen_defense() -> None:
        ensure_defense_quiz_items(quiz_id)
        ensure_defense_debug_items(quiz_id)
        ensure_defense_lab_items(quiz_id)
        if not phase_all_ready(quiz_id, PHASE_DEFENSE, eng.DEFENSE_COUNT):
            ready = sum(
                1
                for r in list_items(quiz_id, PHASE_DEFENSE)
                if r.get("status") == ITEM_STATUS_PRONTO
            )
            raise RuntimeError(f"defense incomplete {ready}/{eng.DEFENSE_COUNT}")

    bench.run_phase("defense", gen_defense)

    def gen_result() -> None:
        _seed_post_lab_session(quiz_id)
        schedule_post_defense_items(quiz_id)
        ok = _wait_until(
            lambda: bool(
                (eng.load_sessions().get(quiz_id + ":score") or {}).get("areas")
            ),
            timeout_sec=900,
        )
        if not ok:
            slots = list_items(quiz_id, PHASE_RESULT_EVAL)
            ready = [r for r in slots if r.get("status") == ITEM_STATUS_PRONTO]
            raise RuntimeError(f"result timeout ready_slots={len(ready)}")

    bench.run_phase("resultado", gen_result)

    total_wall = int((time.perf_counter() - t_total) * 1000)
    phase_order = ["quiz", "debug", PHASE_DEBUG, PHASE_LAB_BRIEF, "debug+lab_prefetch", "defense", PHASE_DEFENSE, "resultado", PHASE_RESULT_EVAL, "other"]

    def sort_key(name: str) -> tuple[int, str]:
        try:
            return (phase_order.index(name), name)
        except ValueError:
            return (99, name)

    print("=== Tempos (parede) por etapa do benchmark ===")
    for name in ("quiz", "debug+lab_prefetch", "defense", "resultado"):
        row = bench.by_phase.get(name)
        if row:
            print(f"  {name}: {row.wall_ms / 1000:.1f}s")
    print(f"  TOTAL parede: {total_wall / 1000:.1f}s")
    print()

    print("=== Tokens LLM por phase (contexto llm_context / fase do item) ===")
    grand_calls = 0
    grand_tokens = 0
    grand_llm_ms = 0
    for name in sorted(bench.by_phase.keys(), key=sort_key):
        row = bench.by_phase[name]
        if row.llm_calls == 0 and row.tokens == 0:
            continue
        print(
            f"  {name:22}  calls={row.llm_calls:3}  tokens={row.tokens:6}  llm_time={row.llm_ms / 1000:.1f}s"
        )
        grand_calls += row.llm_calls
        grand_tokens += row.tokens
        grand_llm_ms += row.llm_ms
    print(f"  {'SOMA LLM':22}  calls={grand_calls:3}  tokens={grand_tokens:6}  llm_time={grand_llm_ms / 1000:.1f}s")
    print()
    print(f"quiz_id={quiz_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())