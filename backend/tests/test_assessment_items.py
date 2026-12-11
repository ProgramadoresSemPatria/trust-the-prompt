"""CRUD e idempotência da tabela assessment_item."""

from __future__ import annotations

import os
import sys
import time
import uuid

import pytest

ASSESSMENT_ROOT = os.path.join(os.path.dirname(__file__), "..", "assessment")
if ASSESSMENT_ROOT not in sys.path:
    sys.path.insert(0, ASSESSMENT_ROOT)

import attempt_db  # noqa: E402
import items  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_db(tmp_path, monkeypatch):
    db_path = tmp_path / "attempts.db"
    monkeypatch.setattr(attempt_db, "DB", db_path)
    attempt_db._connect().close()
    yield


def test_claim_item_idempotent():
    quiz_id = f"q-{uuid.uuid4().hex[:8]}"
    items.ensure_item_rows(quiz_id, items.PHASE_DEBUG, 2)
    assert items.claim_item(quiz_id, items.PHASE_DEBUG, 0) is True
    assert items.claim_item(quiz_id, items.PHASE_DEBUG, 0) is False
    rows = items.list_items(quiz_id, items.PHASE_DEBUG)
    assert rows[0]["status"] == items.ITEM_STATUS_GERANDO


def test_release_stale_generating():
    quiz_id = f"q-{uuid.uuid4().hex[:8]}"
    items.ensure_item_rows(quiz_id, items.PHASE_DEBUG, 1)
    items.claim_item(quiz_id, items.PHASE_DEBUG, 0)
    connection = attempt_db._connect()
    try:
        connection.execute(
            "UPDATE assessment_item SET updated_at = ? WHERE quiz_id = ? AND phase = ? AND slot = 0",
            (time.time() - 3600, quiz_id, items.PHASE_DEBUG),
        )
        connection.commit()
    finally:
        connection.close()
    released = items.release_stale_generating(quiz_id)
    assert released == 1
    row = items.list_items(quiz_id, items.PHASE_DEBUG)[0]
    assert row["status"] == items.ITEM_STATUS_PENDENTE


def test_mark_ready_and_payload():
    quiz_id = f"q-{uuid.uuid4().hex[:8]}"
    items.ensure_item_rows(quiz_id, items.PHASE_DEBUG, 2)
    items.claim_item(quiz_id, items.PHASE_DEBUG, 1)
    items.mark_item_ready(quiz_id, items.PHASE_DEBUG, 1, {"id": "d2", "language": "python"}, prompt_version="t")
    payload = items.items_status_payload(quiz_id)
    assert payload["debug"][1]["ready"] is True
    assert items.phase_all_ready(quiz_id, items.PHASE_DEBUG, 2) is False
    items.mark_item_ready(quiz_id, items.PHASE_DEBUG, 0, {"id": "d1"}, prompt_version="t")
    assert items.phase_all_ready(quiz_id, items.PHASE_DEBUG, 2) is True


def test_ensure_items_partial_then_retry(monkeypatch):
    quiz_id = f"q-{uuid.uuid4().hex[:8]}"
    calls: list[int] = []

    def generator(q: str, slot: int):
        calls.append(slot)
        if slot == 0:
            raise RuntimeError("fail once")
        return {"id": f"d{slot + 1}"}, "v1"

    monkeypatch.setattr(items, "MAX_SLOT_ATTEMPTS", 2)

    def fallback(q: str, slot: int):
        return {"id": f"d{slot + 1}-fb", "language": "python"}

    ok = items.ensure_items(quiz_id, items.PHASE_DEBUG, 2, generator, max_concurrency=1, fallback=fallback)
    assert ok is True
    rows = items.list_items(quiz_id, items.PHASE_DEBUG)
    slot0 = next(r for r in rows if r["slot"] == 0)
    assert slot0["used_fallback"] is True
    assert slot0["status"] == items.ITEM_STATUS_PRONTO