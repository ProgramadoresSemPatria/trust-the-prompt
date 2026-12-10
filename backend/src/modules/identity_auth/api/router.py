from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.modules.identity_auth.api.dependencies import get_current_user
from src.modules.identity_auth.api.schemas import (
    AuthResponse,
    ChangePasswordRequest,
    CheckoutPlanRequest,
    KycStartResponse,
    LoginRequest,
    PasswordChangeResponse,
    PublicProfileResponse,
    RankingResponse,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    UpdateCardRequest,
    UpdateConsentsRequest,
    UpdateProfileRequest,
    UserProfileResponse,
)
from src.modules.identity_auth.application.plans import PlanError, cancel_member, catalog_payload, subscribe
from src.modules.identity_auth.application.login_guard import blocked as login_blocked
from src.modules.identity_auth.application.login_guard import clear_failures as clear_login_failures
from src.modules.identity_auth.application.login_guard import note_failure as note_login_failure
from src.modules.identity_auth.application.profiles import (
    AVATAR_TYPES,
    MAX_AVATAR,
    MAX_CV,
    ProfileDomainError,
    clear_upload,
    ensure_profile,
    list_public_ranking,
    load_public_profile,
    public_view,
    save_avatar,
    save_cv,
    stored_file,
    to_me,
    update_card,
)
from src.modules.identity_auth.application.service import (
    AuthDomainError,
    authenticate_user,
    bump_token_version,
    change_password,
    refresh_user_tokens,
    register_user,
    update_profile,
    update_public_name_consent,
)
from src.modules.identity_auth.domain.models import User
from src.platform.database.base import utc_now
from src.platform.database.session import get_db
from src.platform.security.captcha import CaptchaError, verify_captcha
from src.platform.security.didit import DiditError, create_kyc_session, kyc_commitment, verify_webhook_signature

router = APIRouter(tags=["Identidade e Autenticação"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _me(db: Session, user: User) -> UserProfileResponse:
    return UserProfileResponse.model_validate(to_me(db, user))


@router.post("/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    client_ip = _client_ip(request)
    try:
        verify_captcha(payload.captcha_token, client_ip)
    except CaptchaError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    try:
        user, tokens = register_user(db=db, payload=payload, client_ip=client_ip)
    except AuthDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return AuthResponse(
        user=_me(db, user),
        tokens=TokenResponse(**tokens),
    )


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    client_ip = _client_ip(request)
    if login_blocked(client_ip, payload.email):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas tentativas. Espere alguns minutos.",
        )
    try:
        user, tokens = authenticate_user(db=db, payload=payload)
    except AuthDomainError as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            note_login_failure(client_ip, payload.email)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    clear_login_failures(client_ip, payload.email)
    return AuthResponse(
        user=_me(db, user),
        tokens=TokenResponse(**tokens),
    )


@router.post("/auth/refresh", response_model=TokenResponse)
def refresh(payload: RefreshTokenRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        tokens = refresh_user_tokens(db=db, refresh_token=payload.refresh_token)
    except AuthDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return TokenResponse(**tokens)


@router.post("/auth/logout")
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, bool]:
    bump_token_version(db, current_user)
    return {"ok": True}


@router.get("/plans")
def get_plans() -> dict:
    return catalog_payload()


@router.post("/me/plan", response_model=UserProfileResponse)
def checkout_plan(
    payload: CheckoutPlanRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    try:
        subscribe(db, current_user, payload.interval, payload.method)
    except PlanError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return _me(db, current_user)


@router.post("/me/plan/cancel", response_model=UserProfileResponse)
def cancel_plan(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    cancel_member(db, current_user)
    return _me(db, current_user)


@router.get("/me", response_model=UserProfileResponse)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserProfileResponse:
    return _me(db, current_user)


@router.patch("/me", response_model=UserProfileResponse)
def patch_me(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    try:
        user = update_profile(db, current_user, payload)
    except AuthDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return _me(db, user)


@router.post("/me/password", response_model=PasswordChangeResponse)
def post_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PasswordChangeResponse:
    try:
        tokens = change_password(db, current_user, payload)
    except AuthDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return PasswordChangeResponse(saved=True, tokens=TokenResponse(**tokens))


@router.patch("/me/consents", response_model=UserProfileResponse)
def patch_consents(
    payload: UpdateConsentsRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    try:
        user = update_public_name_consent(db, current_user, payload, client_ip=_client_ip(request))
    except AuthDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return _me(db, user)


@router.patch("/me/card", response_model=UserProfileResponse)
def patch_card(
    payload: UpdateCardRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    try:
        update_card(db, current_user, payload)
    except ProfileDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return _me(db, current_user)


def _read_upload(file: UploadFile, ceiling: int) -> bytes:
    data = file.file.read(ceiling + 1)
    if len(data) > ceiling:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Arquivo grande demais.")
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Arquivo vazio.")
    return data


@router.post("/me/avatar", response_model=UserProfileResponse)
def post_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    data = _read_upload(file, MAX_AVATAR)
    try:
        save_avatar(db, current_user, data)
    except ProfileDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return _me(db, current_user)


@router.post("/me/cv", response_model=UserProfileResponse)
def post_cv(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    data = _read_upload(file, MAX_CV)
    try:
        save_cv(db, current_user, data)
    except ProfileDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return _me(db, current_user)


@router.delete("/me/avatar", response_model=UserProfileResponse)
def delete_avatar(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    clear_upload(db, current_user, "avatar")
    return _me(db, current_user)


@router.delete("/me/cv", response_model=UserProfileResponse)
def delete_cv(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    clear_upload(db, current_user, "cv")
    return _me(db, current_user)


def _suffix(relative: str) -> str:
    if not relative or "." not in relative:
        return ".jpg"
    return "." + relative.rsplit(".", 1)[-1].lower()


def _file_response(relative: str, media: str, download: str | None = None) -> FileResponse:
    path = stored_file(relative)
    if not path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Arquivo não encontrado.")
    headers = {"Cache-Control": "private, no-store"}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{download}"'
    return FileResponse(path, media_type=media, headers=headers)


@router.get("/me/avatar")
def get_my_avatar(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> FileResponse:
    card = current_user.profile or ensure_profile(db, current_user)
    suffix = _suffix(card.avatar_path)
    return _file_response(card.avatar_path, AVATAR_TYPES.get(suffix, "image/jpeg"))


@router.get("/me/cv")
def get_my_cv(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> FileResponse:
    card = current_user.profile or ensure_profile(db, current_user)
    return _file_response(card.cv_path, "application/pdf", "curriculo.pdf")


@router.get("/ranking", response_model=RankingResponse)
def get_ranking(
    db: Session = Depends(get_db),
    track: str = Query(default="fullstack"),
) -> RankingResponse:
    return RankingResponse.model_validate(list_public_ranking(db, track=track))


@router.get("/u/{slug}", response_model=PublicProfileResponse)
def get_public_profile(slug: str, db: Session = Depends(get_db)) -> PublicProfileResponse:
    found = load_public_profile(db, slug)
    if not found:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Perfil não encontrado.")
    user, card = found
    return PublicProfileResponse.model_validate(public_view(db, user, card))


@router.get("/u/{slug}/avatar")
def get_public_avatar(slug: str, db: Session = Depends(get_db)) -> FileResponse:
    found = load_public_profile(db, slug)
    if not found:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Perfil não encontrado.")
    _user, card = found
    suffix = _suffix(card.avatar_path)
    return _file_response(card.avatar_path, AVATAR_TYPES.get(suffix, "image/jpeg"))


@router.get("/u/{slug}/cv")
def get_public_cv(slug: str, db: Session = Depends(get_db)) -> FileResponse:
    found = load_public_profile(db, slug)
    if not found:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Perfil não encontrado.")
    _user, card = found
    return _file_response(card.cv_path, "application/pdf", "curriculo.pdf")


@router.post("/me/kyc/start", response_model=KycStartResponse)
def start_kyc(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KycStartResponse:
    if (getattr(current_user, "kyc_status", "unverified") or "unverified") == "verified":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Sua identidade já foi verificada.")
    try:
        session = create_kyc_session(user_id=current_user.id)
    except DiditError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    current_user.kyc_status = "pending"
    current_user.kyc_session_id = session["session_id"]
    db.add(current_user)
    db.commit()
    return KycStartResponse(
        session_id=session["session_id"],
        verification_url=session["verification_url"],
        kyc_status="pending",
    )


@router.post("/webhooks/didit")
async def didit_webhook(request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    raw_body = await request.body()
    signature = request.headers.get("x-signature-v2") or request.headers.get("x-signature")
    if not verify_webhook_signature(raw_body, signature):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Assinatura do webhook inválida.")
    try:
        payload = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Payload JSON inválido.") from exc

    session_id = str(payload.get("session_id") or "").strip()
    vendor_data = str(payload.get("vendor_data") or "").strip()
    decision = payload.get("decision") if isinstance(payload.get("decision"), dict) else {}
    raw_status = str(payload.get("status") or decision.get("status") or "").strip().lower()

    user = None
    if session_id:
        user = db.scalar(select(User).where(User.kyc_session_id == session_id))
    if not user and vendor_data:
        user = db.scalar(select(User).where(User.id == vendor_data))
    if not user:
        return {"status": "ignored"}

    if raw_status == "approved":
        user.kyc_status = "verified"
        user.kyc_verified_at = utc_now()
        user.kyc_commitment = kyc_commitment(session_id or user.kyc_session_id or "didit", user.id)
    elif raw_status == "declined":
        user.kyc_status = "declined"
    elif raw_status == "abandoned":
        user.kyc_status = "unverified"
    elif raw_status in {"in review", "in progress", "not started", "pending"}:
        user.kyc_status = "pending"

    if session_id and not user.kyc_session_id:
        user.kyc_session_id = session_id
    db.add(user)
    db.commit()
    return {"status": user.kyc_status}
