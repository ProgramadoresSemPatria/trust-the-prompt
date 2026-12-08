"""Monta a trilha só com slugs do catálogo. A IA, se existir, só escolhe entre eles."""

from __future__ import annotations

import json
import math
from collections import defaultdict

from src.modules.study_path.application.catalog import CODE, PREREQ, THEMES
from src.modules.study_path.domain.models import ContentItem

LEARN_BELOW = 70
STRONG_FROM = 70


def _level(score: float) -> str:
    if score <= 40:
        return "basic"
    if score <= 70:
        return "intermediate"
    return "advanced"


def _pick(pool: list[ContentItem], kind: str, level: str) -> ContentItem | None:
    same = [item for item in pool if item.kind == kind and item.level == level]
    if same:
        return same[0]
    any_kind = [item for item in pool if item.kind == kind]
    return any_kind[0] if any_kind else None


def _sort_themes(weak: list[str]) -> list[str]:
    remaining = set(weak)
    ordered: list[str] = []
    while remaining:
        ready = [
            theme
            for theme in remaining
            if all(need not in remaining for need in PREREQ.get(theme, []))
        ]
        if not ready:
            ready = [next(iter(remaining))]
        ready.sort(key=lambda theme: weak.index(theme) if theme in weak else 99)
        pick = ready[0]
        ordered.append(pick)
        remaining.remove(pick)
    return ordered


def _step(step_id: str, kind: str, item: ContentItem, locked: bool = False) -> dict:
    return {
        "id": step_id,
        "type": kind,
        "title": item.title,
        "resource_slug": item.slug,
        "duration_min": item.duration_min,
        "locked": locked,
        "status": "todo",
    }


def build_payload(
    areas: list[dict],
    catalog: list[ContentItem],
    weekly_hours: int,
    *,
    timed: bool = False,
    low_confidence: list[str] | None = None,
) -> dict:
    hours = max(2, min(int(weekly_hours or 5), 20))
    by_theme: dict[str, list[ContentItem]] = defaultdict(list)
    for item in catalog:
        by_theme[item.theme].append(item)

    scored = []
    for area in areas:
        name = str(area.get("name") or "").strip()
        if name not in THEMES:
            continue
        scored.append({"name": name, "score": float(area.get("score") or 0)})
    scored.sort(key=lambda item: item["score"])

    weak = [item["name"] for item in scored if item["score"] < LEARN_BELOW]
    strong = [item for item in scored if item["score"] >= STRONG_FROM]
    weak = _sort_themes(weak)

    modules = []
    gaps: list[dict] = []
    total_min = 0
    for index, theme in enumerate(weak):
        score = next(item["score"] for item in scored if item["name"] == theme)
        level = _level(score)
        pool = by_theme.get(theme) or []
        steps = []
        sequence = [
            ("diagnose", "diagnose", "basic"),
            ("concept", "video", "basic" if level == "basic" else "intermediate"),
            ("reading", "reading", "basic" if level == "basic" else "intermediate"),
            ("flashcards", "flashcard", "basic"),
            ("practice", "exercise", "intermediate" if timed or level != "basic" else "basic"),
            ("checkpoint", "checkpoint", "basic"),
        ]
        for kind, catalog_kind, want_level in sequence:
            item = _pick(pool, catalog_kind, want_level)
            if not item:
                gaps.append({"theme": theme, "note": f"Faltou material {catalog_kind} ({want_level}) no catálogo."})
                continue
            steps.append(_step(f"{theme}:{kind}", kind, item))
            total_min += item.duration_min
        if not steps:
            continue
        modules.append(
            {
                "id": f"mod-{CODE_SAFE(theme)}",
                "theme": theme,
                "kind": "learn",
                "score": round(score),
                "target": 70,
                "goal": f"Subir de {round(score)} para 70 em {theme}",
                "confidence": "baixa" if theme in (low_confidence or []) else "ok",
                "status": "open" if index == 0 else "locked",
                "steps": steps,
            }
        )

    for item in strong:
        theme = item["name"]
        pool = by_theme.get(theme) or []
        project = _pick(pool, "project", "intermediate")
        flash = _pick(pool, "flashcard", "basic")
        steps = []
        if flash:
            steps.append(_step(f"{theme}:review-cards", "flashcards", flash))
            total_min += flash.duration_min
        if project:
            steps.append(_step(f"{theme}:project", "project", project))
            total_min += project.duration_min
        if not steps:
            continue
        modules.append(
            {
                "id": f"rev-{CODE_SAFE(theme)}",
                "theme": theme,
                "kind": "review",
                "score": round(item["score"]),
                "target": round(item["score"]),
                "goal": f"Manter {theme} com desafios opcionais",
                "confidence": "ok",
                "status": "open",
                "steps": steps,
            }
        )

    weeks = max(1, math.ceil(total_min / max(hours * 60, 60)))
    top = strong[-1] if strong else (scored[-1] if scored else None)
    low = scored[0] if scored else None
    if top:
        message = (
            f"Em {top['name']} você fez {round(top['score'])}. Isso é chão, não teto. "
            f"A trilha começa pelo que mais faltou"
            + (f": {low['name']} com {round(low['score'])}." if low else ".")
        )
    else:
        message = "A trilha segue a ordem do que mais faltou na prova, com material do catálogo."

    return {
        "message": message,
        "strengths": [f"{item['name']} · {round(item['score'])}" for item in scored[-3:][::-1] if item["score"] >= 55] or [f"{top['name']} · {round(top['score'])}" if top else "Você terminou a prova"],
        "priorities": [f"{name}" for name in weak[:4]],
        "weeks": weeks,
        "weekly_hours": hours,
        "total_min": total_min,
        "modules": modules,
        "gaps": gaps,
    }


def CODE_SAFE(theme: str) -> str:
    return CODE.get(theme, theme.lower().replace(" ", "-")[:12])


def validate_payload(payload: dict, catalog: list[ContentItem]) -> dict:
    slugs = {item.slug for item in catalog}
    modules = []
    gaps = list(payload.get("gaps") or [])
    for module in payload.get("modules") or []:
        steps = []
        for step in module.get("steps") or []:
            slug = step.get("resource_slug")
            if slug not in slugs:
                gaps.append({"theme": module.get("theme") or "", "note": f"Recurso fora do catálogo ignorado: {slug}"})
                continue
            steps.append(step)
        if steps:
            module = dict(module)
            module["steps"] = steps
            modules.append(module)
    body = dict(payload)
    body["modules"] = modules
    body["gaps"] = gaps
    return body


def try_llm_payload(areas: list[dict], catalog: list[ContentItem], weekly_hours: int) -> dict | None:
    try:
        from src.modules.study_path.application.llm import refine_trail
    except Exception:
        return None
    slim = [
        {
            "slug": item.slug,
            "theme": item.theme,
            "kind": item.kind,
            "level": item.level,
            "title": item.title,
            "duration_min": item.duration_min,
        }
        for item in catalog
    ]
    raw = refine_trail(areas, slim, weekly_hours)
    if not raw:
        return None
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or not data.get("modules"):
        return None
    return data
