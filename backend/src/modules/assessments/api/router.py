import logging
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.modules.assessments.api.schemas import (
    ChatBody,
    DebugRunBody,
    DefenseBody,
    DraftBody,
    ExamRef,
    FixesBody,
    NotificationDispatchResponse,
    QuizGrade,
    QuizStart,
    SaveBody,
    ScoreBody,
    TerminalBody,
)
from src.modules.assessments.application.certificate_pdf import render_certificate_pdf
from src.modules.assessments.application.certificates import (
    public_key_fingerprint,
    public_key_pem,
    sign_payload,
    signature_algorithm,
    valid_until,
    verify_signature,
)
from src.modules.assessments.application.notifications import dispatch_expiration_emails
from src.modules.assessments.domain.models import Assessment, Certificate
from src.modules.assessments.engine import (
    abandon_exam,
    catalog_slug,
    exam_slug,
    run_debug,
    run_debug_check,
    run_defense,
    run_draft,
    run_fixes,
    run_generation,
    run_phase_enter,
    run_grade,
    EARLY_PREFETCH_ENABLED,
    load_sessions,
    run_prefetch,
    run_post_defense_scoring,
    schedule_stage_pipeline,
    run_progress,
    run_project,
    run_project_chat,
    run_project_save,
    QUIZ_QUESTION_COUNT,
    run_quiz,
    run_score,
    run_terminal,
    snapshot_session,
    with_user,
)
from src.modules.identity_auth.api.dependencies import get_current_user, require_roles
from src.modules.identity_auth.application.service import public_name_allowed
from src.modules.identity_auth.application.plans import has_study_path, wait_days_for
from src.modules.identity_auth.domain.models import User, UserRole
from src.config.llm import load_llm_config
from src.config.settings import get_settings
from src.modules.tracks_catalog.domain.models import Track
from src.platform.database.session import get_db

router = APIRouter(prefix="/assessments", tags=["Prova"])
verify_router = APIRouter(tags=["Certificado"])
notifications_router = APIRouter(tags=["Notificações"])
logger = logging.getLogger(__name__)
_QUIZ_FIRST_QUESTION_SERVED_LOCK = threading.Lock()
_QUIZ_FIRST_QUESTION_SERVED: set[str] = set()


def _log_first_quiz_question_served(quiz_id: str, source: str) -> None:
    with _QUIZ_FIRST_QUESTION_SERVED_LOCK:
        if quiz_id in _QUIZ_FIRST_QUESTION_SERVED:
            return
        _QUIZ_FIRST_QUESTION_SERVED.add(quiz_id)
    try:
        meta = load_sessions().get(quiz_id + ":meta") or {}
        request_started = float(meta.get("quiz_request_started_perf") or 0.0)
        elapsed_ms = int((time.perf_counter() - request_started) * 1000) if request_started > 0 else -1
    except Exception:
        elapsed_ms = -1
    logger.info(
        "quiz_first_question_served quiz_id=%s elapsed_since_click_ms=%s source=%s",
        quiz_id,
        elapsed_ms,
        source,
    )
    print(
        f"[quiz-timing] primeira pergunta entregue ao frontend quiz_id={quiz_id} ms_desde_clique={elapsed_ms} origem={source}",
        flush=True,
    )


@router.post("/warmup/embedder", status_code=status.HTTP_202_ACCEPTED)
def warmup_embedder():
    from store import schedule_embedding_model_warmup

    return {"status": schedule_embedding_model_warmup()}


def _sanitized_engine_error(exc: RuntimeError) -> str:
    message = str(exc)
    api_key = load_llm_config().api_key
    if api_key:
        message = message.replace(api_key, "[chave redigida]")
    # HTTP errors can carry a provider response body; omit it to avoid logging
    # echoed prompt content. Keep transport diagnostics such as invalid URLs.
    message = re.sub(
        r"(Modelo HTTP \d+: )(?!falha de conexão).*",
        r"\1[detalhes do provedor omitidos]",
        message,
        flags=re.IGNORECASE | re.DOTALL,
    )
    message = re.sub(
        r"(?i)(authorization\s*[:=]\s*(?:bearer\s+)?)[^\s,;\"']+",
        r"\1[redigido]",
        message,
    )
    message = re.sub(r"(?i)bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [redigido]", message)
    return message


def _ok(payload: dict):
    if isinstance(payload, dict) and payload.get("error"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=payload["error"])
    return payload


def _call_engine(fn, body: dict):
    try:
        return _ok(fn(body))
    except RuntimeError as exc:
        logger.error(
            "Falha no motor de avaliação (%s): %s",
            type(exc).__name__,
            _sanitized_engine_error(exc),
        )
        message = str(exc)
        if "LLM_API_KEY" in message or "GROK_API_KEY" in message:
            detail = "Configure LLM_API_KEY ou GROK_API_KEY no ambiente do servidor."
        elif "ocupada" in message.lower():
            detail = "A sessão da prova está ocupada. Tente novamente em instantes."
        else:
            detail = "O serviço de IA está temporariamente indisponível. Tente novamente em instantes."
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=detail) from exc


def _load_attempt(db: Session, quiz_id: str, user: User) -> Assessment:
    row = db.scalar(select(Assessment).where(Assessment.quiz_id == quiz_id, Assessment.user_id == user.id))
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tentativa não encontrada.")
    return row


def _body(payload, user: User, row: Assessment) -> dict:
    if hasattr(payload, "model_dump"):
        raw = payload.model_dump()
    elif isinstance(payload, dict):
        raw = dict(payload)
    else:
        raw = {}
    data = with_user(raw, user.id)
    data["quizId"] = row.quiz_id
    data["token"] = row.exam_token or data.get("token") or ""
    return data


def _remember(db: Session, row: Assessment) -> None:
    try:
        row.session_log = snapshot_session(row.quiz_id)
    except RuntimeError:
        return
    db.add(row)
    db.commit()


def _aware(stamp: datetime | None) -> datetime | None:
    if stamp is None:
        return None
    if stamp.tzinfo is None:
        return stamp.replace(tzinfo=timezone.utc)
    return stamp


def _open_row(db: Session, user_id: str) -> Assessment | None:
    return db.scalar(
        select(Assessment)
        .where(Assessment.user_id == user_id, Assessment.status == "in_progress")
        .order_by(Assessment.updated_at.desc())
    )


COOLDOWN_STATUSES = ("completed", "abandoned")


def _retry_at(db: Session, user_id: str, track: str, days: int) -> datetime | None:
    aliases = {exam_slug(track), catalog_slug(track), track}
    row = db.scalar(
        select(Assessment)
        .where(
            Assessment.user_id == user_id,
            Assessment.track.in_(aliases),
            Assessment.status.in_(COOLDOWN_STATUSES),
            Assessment.finished_at.is_not(None),
        )
        .order_by(Assessment.finished_at.desc())
    )
    finished = _aware(row.finished_at if row else None)
    if not finished:
        return None
    until = finished + timedelta(days=days)
    if until > datetime.now(timezone.utc):
        return until
    return None


@router.get("")
def list_assessments(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Assessment).where(Assessment.user_id == user.id).order_by(Assessment.started_at.desc())
    ).all()
    certs = {}
    if rows:
        certs = {
            item.assessment_id: item.id
            for item in db.scalars(select(Certificate).where(Certificate.assessment_id.in_([row.id for row in rows]))).all()
        }
    locks = {}
    seen = set()
    days = wait_days_for(user)
    for row in rows:
        if row.status not in COOLDOWN_STATUSES or row.track in seen:
            continue
        seen.add(row.track)
        until = _retry_at(db, user.id, row.track, days)
        if until:
            locks[row.track] = until.isoformat()
    return {
        "attempts": [
            {
                "quiz_id": row.quiz_id,
                "track": row.track,
                "status": row.status,
                "started_at": row.started_at,
                "finished_at": row.finished_at,
                "final_score": float(row.final_score) if row.final_score is not None else None,
                "level": row.level,
                "certificate_id": certs.get(row.id),
            }
            for row in rows
        ],
        "locks": locks,
        "wait_days": days,
        "plan": getattr(user, "plan", "free") or "free",
        "has_study_path": has_study_path(user),
    }


@router.post("")
def start_assessment(
    payload: QuizStart,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    request_started_perf = time.perf_counter()
    logger.info("quiz_request_received user_id=%s track=%s", user.id, payload.area)
    print(f"[quiz-timing] requisição recebida user_id={user.id} trilha={payload.area}", flush=True)
    open_row = _open_row(db, user.id)
    if open_row:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": "Você já tem uma prova em andamento.",
                "quizId": open_row.quiz_id,
                "track": open_row.track,
            },
        )
    if get_settings().kyc_required and (getattr(user, "kyc_status", "unverified") or "unverified") != "verified":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "kyc_required",
                "error": "Verifique sua identidade para iniciar a avaliação.",
            },
        )
    track = exam_slug(payload.area)
    days = wait_days_for(user)
    until = _retry_at(db, user.id, track, days)
    if until:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": f"A próxima prova desta trilha libera em {days} dias no plano {('Membro' if days == 10 else 'Free')}.",
                "retry_at": until.isoformat(),
                "track": track,
                "wait_days": days,
            },
        )
    body = with_user(payload.model_dump(), user.id)
    body["_quiz_request_started_perf"] = request_started_perf
    result = _call_engine(run_quiz, body)
    questions = result.get("questions") if isinstance(result, dict) else None
    streaming = isinstance(result, dict) and result.get("status") == "generating"
    if not streaming and (not isinstance(questions, list) or len(questions) != QUIZ_QUESTION_COUNT):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A prova não montou as {QUIZ_QUESTION_COUNT} perguntas. Tente de novo.",
        )
    still_open = _open_row(db, user.id)
    if still_open:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": "Você já tem uma prova em andamento.",
                "quizId": still_open.quiz_id,
                "track": still_open.track,
            },
        )
    row = Assessment(
        user_id=user.id,
        quiz_id=str(result["quizId"]),
        track=str(result.get("area") or payload.area),
        status="in_progress",
        exam_token=str(result.get("token") or ""),
    )
    db.add(row)
    db.commit()
    _remember(db, row)
    response_ms = int((time.perf_counter() - request_started_perf) * 1000)
    logger.info(
        "quiz_start_api_response quiz_id=%s status=%s initial_questions=%s ms=%s",
        row.quiz_id,
        result.get("status") or "ready",
        len(questions) if isinstance(questions, list) else 0,
        response_ms,
    )
    print(
        f"[quiz-timing] resposta inicial da API quiz_id={row.quiz_id} status={result.get('status') or 'ready'} perguntas_iniciais={len(questions) if isinstance(questions, list) else 0} ms_desde_clique={response_ms}",
        flush=True,
    )
    if isinstance(questions, list) and questions:
        _log_first_quiz_question_served(row.quiz_id, "start_response")
    return result


@router.post("/phase-enter")
def phase_enter(payload: DraftBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _load_attempt(db, payload.quizId, user)
    phase = str(payload.phase or payload.kind or "quiz")
    return _call_engine(
        run_phase_enter,
        _body({"quizId": row.quiz_id, "phase": phase}, user, row),
    )


@router.get("/generation")
def generation_status(
    quizId: str,
    phase: str = "",
    after: int = -1,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = _load_attempt(db, quizId, user)
    result = _call_engine(
        run_generation,
        {
            "quizId": row.quiz_id,
            "token": row.exam_token,
            "userId": str(user.id),
            "phase": phase,
            "after": after,
        },
    )
    if phase == "quiz":
        generation = result.get("generation") if isinstance(result, dict) else None
        stream = generation.get("stream") if isinstance(generation, dict) else None
        items = stream.get("items") if isinstance(stream, dict) else None
        if isinstance(items, list) and any(int(item.get("slot", -1)) == 0 for item in items if isinstance(item, dict)):
            _log_first_quiz_question_served(row.quiz_id, "generation_poll")
    return result


@router.get("/current")
def current_assessment(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.scalar(
        select(Assessment)
        .where(Assessment.user_id == user.id, Assessment.status == "in_progress")
        .order_by(Assessment.updated_at.desc())
    )
    if not row:
        return {"quizId": None, "phase": ""}
    return _call_engine(run_progress, {"quizId": row.quiz_id, "token": row.exam_token, "userId": str(user.id)})


@router.post("/abandon")
def abandon(payload: ExamRef, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _load_attempt(db, payload.quizId, user)
    if row.status != "in_progress":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Essa prova já foi encerrada.")
    _call_engine(abandon_exam, _body(payload, user, row))
    row.status = "abandoned"
    row.finished_at = datetime.now(timezone.utc)
    db.add(row)
    db.commit()
    return {"ok": True, "quizId": row.quiz_id}


@router.post("/progress")
def progress(payload: ExamRef, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _load_attempt(db, payload.quizId, user)
    return _call_engine(run_progress, _body(payload, user, row))


@router.post("/draft")
def draft(payload: DraftBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _load_attempt(db, payload.quizId, user)
    result = _call_engine(run_draft, _body(payload, user, row))
    _remember(db, row)
    return result


@router.post("/grade")
def grade(
    payload: QuizGrade,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = _load_attempt(db, payload.quizId, user)
    result = _call_engine(run_grade, _body(payload, user, row))
    _remember(db, row)
    if isinstance(result, dict) and result.get("saved"):
        background_tasks.add_task(schedule_stage_pipeline, row.quiz_id, "quiz")
    return result


@router.post("/debug")
def debug(
    payload: ExamRef,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    started = time.perf_counter()
    row = _load_attempt(db, payload.quizId, user)
    engine_started = time.perf_counter()
    engine_ms = 0
    persist_ms = 0
    try:
        result = _call_engine(run_debug, _body(payload, user, row))
        engine_ms = int((time.perf_counter() - engine_started) * 1000)
        persist_started = time.perf_counter()
        if not (isinstance(result, dict) and result.get("status") == "generating"):
            _remember(db, row)
        persist_ms = int((time.perf_counter() - persist_started) * 1000)
        return result
    finally:
        logger.info(
            "debug_route engine_ms=%s snapshot_persist_ms=%s response_ms=%s",
            engine_ms or int((time.perf_counter() - engine_started) * 1000),
            persist_ms,
            int((time.perf_counter() - started) * 1000),
        )


@router.post("/debug/run")
def debug_run(payload: DebugRunBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _load_attempt(db, payload.quizId, user)
    result = _call_engine(run_debug_check, _body(payload, user, row))
    _remember(db, row)
    return result


@router.post("/debug/save")
def debug_save(
    payload: FixesBody,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = _load_attempt(db, payload.quizId, user)
    result = _call_engine(run_fixes, _body(payload, user, row))
    _remember(db, row)
    if isinstance(result, dict) and result.get("saved"):
        background_tasks.add_task(schedule_stage_pipeline, row.quiz_id, "debug")
    return result


@router.post("/project")
def project(payload: ExamRef, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _load_attempt(db, payload.quizId, user)
    result = _call_engine(run_project, _body(payload, user, row))
    _remember(db, row)
    return result


@router.post("/project/chat")
def project_chat(payload: ChatBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _load_attempt(db, payload.quizId, user)
    result = _call_engine(run_project_chat, _body(payload, user, row))
    _remember(db, row)
    return result


@router.post("/project/save")
def project_save(
    payload: SaveBody,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = _load_attempt(db, payload.quizId, user)
    result = _call_engine(run_project_save, _body(payload, user, row))
    _remember(db, row)
    if payload.final and isinstance(result, dict) and result.get("saved"):
        background_tasks.add_task(schedule_stage_pipeline, row.quiz_id, "lab")
    return result


@router.post("/project/run")
def project_run(payload: TerminalBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _load_attempt(db, payload.quizId, user)
    result = _call_engine(run_terminal, _body(payload, user, row))
    _remember(db, row)
    return result


@router.post("/defense")
def defense(
    payload: DefenseBody,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = _load_attempt(db, payload.quizId, user)
    result = _call_engine(run_defense, _body(payload, user, row))
    _remember(db, row)
    if payload.stage != "draft" and isinstance(result, dict) and result.get("saved"):
        background_tasks.add_task(run_post_defense_scoring, row.quiz_id)
    return result


@router.post("/score")
def score(payload: ScoreBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _load_attempt(db, payload.quizId, user)
    result = _call_engine(run_score, _body(payload, user, row))
    if payload.generate and isinstance(result, dict) and result.get("areas"):
        row.status = "completed"
        row.finished_at = datetime.now(timezone.utc)
        row.final_score = result.get("average")
        row.level = result.get("level")
        row.competency_scores = result
        db.commit()
    _remember(db, row)
    return result


@router.post("/certificate")
def issue_certificate(payload: ExamRef, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _load_attempt(db, payload.quizId, user)
    if row.status != "completed" or not row.competency_scores:
        raise HTTPException(status_code=400, detail="Feche a nota antes de emitir o certificado.")
    existing = db.scalar(select(Certificate).where(Certificate.assessment_id == row.id))
    if existing:
        return {
            "id": existing.id,
            "payload": existing.payload,
            "payload_hash": existing.payload_hash,
            "signature": existing.signature,
            "valid_until": existing.valid_until,
        }
    days = 180
    track = db.scalar(select(Track).where(Track.slug == catalog_slug(row.track)))
    if track:
        days = track.certificate_validity_days
    until = valid_until(days)
    kyc_verified = (getattr(user, "kyc_status", "unverified") or "unverified") == "verified"
    kyc_proof = (getattr(user, "kyc_commitment", "") or "") if kyc_verified else ""
    body = {
        "assessment_id": row.id,
        "quiz_id": row.quiz_id,
        "track": row.track,
        "name": user.full_name if public_name_allowed(user) else "Candidato",
        "level": row.level,
        "score": float(row.final_score or 0),
        "areas": (row.competency_scores or {}).get("areas") or [],
        "validation_confidence": (row.competency_scores or {}).get("validation_confidence")
        or {"level": "inconclusiva", "reasons": ["A defesa adaptativa não foi registrada nesta tentativa."]},
        "kyc_verified": kyc_verified,
        "kyc_commitment": kyc_proof or None,
        "key_id": public_key_fingerprint(),
        "algorithm": "Ed25519",
        "issued_at": datetime.now(timezone.utc).isoformat(),
        "valid_until": until.isoformat(),
    }
    digest, signature = sign_payload(body)
    cert = Certificate(
        assessment_id=row.id,
        payload=body,
        payload_hash=digest,
        signature=signature,
        valid_until=until,
    )
    db.add(cert)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Certificate).where(Certificate.assessment_id == row.id))
        if not existing:
            raise
        cert = existing
    else:
        db.refresh(cert)
    return {
        "id": cert.id,
        "payload": cert.payload,
        "payload_hash": cert.payload_hash,
        "signature": cert.signature,
        "algorithm": signature_algorithm(cert.signature),
        "key_id": (cert.payload or {}).get("key_id") if isinstance(cert.payload, dict) else None,
        "valid_until": _aware(cert.valid_until),
    }


@router.get("/review")
def review_queue(user: User = Depends(require_roles(UserRole.REVIEWER, UserRole.ADMIN)), db: Session = Depends(get_db)):
    rows = db.scalars(select(Assessment).where(Assessment.status == "completed").order_by(Assessment.updated_at.desc())).all()
    return [
        {
            "id": item.id,
            "quiz_id": item.quiz_id,
            "track": item.track,
            "score": float(item.final_score or 0),
            "level": item.level,
            "user_id": item.user_id,
        }
        for item in rows
    ]


@verify_router.get("/certificates/public-key")
def get_certificate_public_key():
    return {
        "algorithm": "Ed25519",
        "key_id": public_key_fingerprint(),
        "public_key_pem": public_key_pem(),
    }


@verify_router.get("/verify/{certificate_id}")
def verify_certificate(certificate_id: str, db: Session = Depends(get_db)):
    cert = db.scalar(select(Certificate).where(Certificate.id == certificate_id))
    if not cert:
        raise HTTPException(status_code=404, detail="Certificado não encontrado.")
    signature_ok = verify_signature(cert.payload, cert.payload_hash, cert.signature)
    expires_at = _aware(cert.valid_until)
    expired = bool(expires_at is not None and expires_at <= datetime.now(timezone.utc))
    valid = signature_ok and not expired
    algo = signature_algorithm(cert.signature)
    cert_payload = cert.payload if isinstance(cert.payload, dict) else {}
    return {
        "valid": valid,
        "expired": expired,
        "signature_ok": signature_ok,
        "algorithm": algo,
        "key_id": cert_payload.get("key_id") or (public_key_fingerprint() if algo == "Ed25519" else None),
        "public_key_pem": public_key_pem() if algo == "Ed25519" else None,
        "kyc_verified": bool(cert_payload.get("kyc_verified")) if signature_ok else False,
        "kyc_commitment": cert_payload.get("kyc_commitment") if signature_ok else None,
        "payload": cert.payload if signature_ok else None,
        "payload_hash": cert.payload_hash,
        "signature": cert.signature,
        "valid_until": expires_at,
    }


@verify_router.get("/verify/{certificate_id}/pdf")
def download_certificate_pdf(certificate_id: str, db: Session = Depends(get_db)) -> Response:
    cert = db.scalar(select(Certificate).where(Certificate.id == certificate_id))
    if not cert:
        raise HTTPException(status_code=404, detail="Certificado não encontrado.")
    signature_ok = verify_signature(cert.payload, cert.payload_hash, cert.signature)
    if not signature_ok:
        raise HTTPException(status_code=400, detail="Assinatura do certificado inválida.")
    expires_at = _aware(cert.valid_until)
    expired = bool(expires_at is not None and expires_at <= datetime.now(timezone.utc))
    settings = get_settings()
    site_url = settings.public_site_url.strip() or settings.next_public_site_url.strip()
    site_url = site_url.rstrip("/")
    if not site_url:
        for origin in settings.cors_origins:
            parsed_origin = urlsplit(origin.strip())
            hostname = (parsed_origin.hostname or "").lower()
            is_local = (
                hostname == "localhost"
                or hostname.endswith(".localhost")
                or hostname in {"127.0.0.1", "::1"}
            )
            if parsed_origin.scheme in {"http", "https"} and hostname and not is_local:
                site_url = origin.strip().rstrip("/")
                break
    pdf_bytes = render_certificate_pdf(
        cert.id,
        cert.payload if isinstance(cert.payload, dict) else {},
        cert.payload_hash,
        cert.signature,
        expires_at,
        expired=expired,
        site_url=site_url,
    )
    safe_id = re.sub(r"[^A-Za-z0-9_-]+", "", cert.id) or "certificado"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="certificado-{safe_id}.pdf"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@notifications_router.post("/notifications/dispatch", response_model=NotificationDispatchResponse)
def dispatch_notifications(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> NotificationDispatchResponse:
    return NotificationDispatchResponse(emails_sent=dispatch_expiration_emails(db))
