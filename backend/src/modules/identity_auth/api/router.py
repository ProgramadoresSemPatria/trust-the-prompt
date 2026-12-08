from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.modules.identity_auth.api.dependencies import get_current_user
from src.modules.identity_auth.api.schemas import (
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    PublicProfileResponse,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    UpdateCardRequest,
    UpdateConsentsRequest,
    UpdateProfileRequest,
    UserProfileResponse,
)
from src.modules.identity_auth.application.login_guard import blocked as login_blocked
from src.modules.identity_auth.application.login_guard import note_failure as note_login_failure
from src.modules.identity_auth.application.profiles import (
    AVATAR_TYPES,
    MAX_AVATAR,
    MAX_CV,
    drop_named,
    ensure_profile,
    load_public_profile,
    public_view,
    save_named,
    sniff_image,
    sniff_pdf,
    stored_file,
    to_me,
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
from src.modules.identity_auth.domain.models import Profile, User
from src.platform.database.session import get_db

router = APIRouter(tags=["Identidade e Autenticação"])


def _me(db: Session, user: User) -> UserProfileResponse:
    return UserProfileResponse.model_validate(to_me(db, user))


@router.post("/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    client_ip = request.client.host if request.client else None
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
    client_ip = request.client.host if request.client else None
    if login_blocked(client_ip):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Muitas tentativas. Espere alguns minutos.")
    try:
        user, tokens = authenticate_user(db=db, payload=payload)
    except AuthDomainError as exc:
        if exc.status_code == 401:
            note_login_failure(client_ip)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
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


@router.post("/me/password")
def post_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    try:
        change_password(db, current_user, payload)
    except AuthDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return {"saved": True}


@router.patch("/me/consents", response_model=UserProfileResponse)
def patch_consents(
    payload: UpdateConsentsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    try:
        user = update_public_name_consent(db, current_user, payload)
    except AuthDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return _me(db, user)


@router.patch("/me/card", response_model=UserProfileResponse)
def patch_card(
    payload: UpdateCardRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    card = ensure_profile(db, current_user)
    taken = db.scalar(select(Profile).where(Profile.slug == payload.slug, Profile.user_id != current_user.id))
    if taken:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Este endereço já está em uso.")
    card.headline = payload.headline
    card.github = payload.github
    card.linkedin = payload.linkedin
    card.contact_email = payload.contact_email
    card.slug = payload.slug
    card.is_public = payload.is_public
    card.show_contact = payload.show_contact
    db.add(card)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Este endereço já está em uso.") from exc
    db.refresh(card)
    current_user.profile = card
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
    suffix = sniff_image(data)
    if not suffix:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Envie uma foto jpg, png ou webp.")
    card = ensure_profile(db, current_user)
    card.avatar_path = save_named(current_user.id, "avatar", suffix, data)
    db.add(card)
    db.commit()
    db.refresh(card)
    current_user.profile = card
    return _me(db, current_user)


@router.post("/me/cv", response_model=UserProfileResponse)
def post_cv(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    data = _read_upload(file, MAX_CV)
    if not sniff_pdf(data):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Envie o currículo em PDF.")
    card = ensure_profile(db, current_user)
    card.cv_path = save_named(current_user.id, "cv", ".pdf", data)
    db.add(card)
    db.commit()
    db.refresh(card)
    current_user.profile = card
    return _me(db, current_user)


def _clear_upload(db: Session, current_user: User, field: str) -> UserProfileResponse:
    card = ensure_profile(db, current_user)
    if field == "avatar":
        drop_named(card.avatar_path)
        card.avatar_path = ""
    else:
        drop_named(card.cv_path)
        card.cv_path = ""
    db.add(card)
    db.commit()
    db.refresh(card)
    current_user.profile = card
    return _me(db, current_user)


@router.delete("/me/avatar", response_model=UserProfileResponse)
def delete_avatar(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    return _clear_upload(db, current_user, "avatar")


@router.delete("/me/cv", response_model=UserProfileResponse)
def delete_cv(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    return _clear_upload(db, current_user, "cv")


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
