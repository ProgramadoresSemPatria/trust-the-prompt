"""Regressão: poll de projeto não deve disparar LLM repetido."""

from __future__ import annotations

import os
import sys

import pytest

ASSESSMENT_ROOT = os.path.join(os.path.dirname(__file__), "..", "assessment")
if ASSESSMENT_ROOT not in sys.path:
    sys.path.insert(0, ASSESSMENT_ROOT)

import attempt_db  # noqa: E402
import main as eng  # noqa: E402


def test_run_project_idempotent_without_lab_regen(monkeypatch, tmp_path):
    monkeypatch.setattr(attempt_db, "DB", tmp_path / "attempts.db")
    attempt_db._connect().close()
    quiz = "loopquiz01"
    brief = {
        "title": "Lab",
        "brief": "Faça",
        "pieces": [{"name": "main", "file": "main.py"}],
        "acceptance": ["ok"],
        "tests": [],
        "files": [{"name": "main.py", "code": "def f():\n  return 1\n"}],
    }
    sessions = {
        f"{quiz}:meta": {"userId": "u1", "area": "fullstack", "token": "t"},
        f"{quiz}:project-brief": brief,
        f"{quiz}:pipeline": {"jobs": {"quiz:perguntas_defesa": {"status": "ready"}}},
    }
    calls = {"n": 0}

    def fake_ask(*_a, **_k):
        calls["n"] += 1
        return {"ok": True}, 1

    monkeypatch.setattr(eng, "ask_json", fake_ask)
    eng.save_sessions(sessions, quiz)
    for _ in range(5):
        eng.run_project({"quizId": quiz, "token": "t", "userId": "u1"})
    assert calls["n"] == 0