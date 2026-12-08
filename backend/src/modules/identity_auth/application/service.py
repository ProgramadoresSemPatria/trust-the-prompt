from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from src.config.settings import get_settings
from src.modules.identity_auth.api.schemas import ChangePasswordRequest, LoginRequest, RegisterRequest, UpdateConsentsRequest, UpdateProfileRequest
from src.modules.identity_auth.application.profiles import make_slug
from src.modules.identity_auth.domain.models import ConsentType, Profile, User, UserConsent, UserRole, UserStatus
from src.platform.database.base import utc_now
from src.platform.security.jwt import TokenError, create_access_token, create_refresh_token, decode_token
from src.platform.security.password import hash_ip_address, hash_password, verify_dummy_password, verify_password


class AuthDomainError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _token_version(user: User) -> int:
    return int(getattr(user, "token_version", 0) or 0)


def _build_tokens(user: User) -> dict[str, str]:
    version = _token_version(user)
    return {
        "access_token": create_access_token(user_id=user.id, role=user.role, version=version),
        "refresh_token": create_refresh_token(user_id=user.id, role=user.role, version=version),
        "token_type": "bearer",
    }


def bump_token_version(db: Session, user: User) -> User:
    user.token_version = _token_version(user) + 1
    db.add(user)
    db.commit()
    loaded = load_user(db, user.id)
    assert loaded is not None
    return loaded


def register_user(db: Session, payload: RegisterRequest, client_ip: str | None = None) -> tuple[User, dict[str, str]]:
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing:
        raise AuthDomainError("Já existe uma conta cadastrada com este e-mail.", status_code=409)

    settings = get_settings()
    ip_hash = hash_ip_address(client_ip, salt=settings.jwt_secret_key)

    user = User(
        full_name=payload.full_name,
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role=UserRole.CANDIDATE.value,
        status=UserStatus.ACTIVE.value,
    )

    consents = [
        UserConsent(
            consent_type=ConsentType.TERMS.value,
            policy_version=settings.terms_policy_version,
            ip_hash=ip_hash,
        ),
        UserConsent(
            consent_type=ConsentType.PRIVACY_LGPD.value,
            policy_version=settings.privacy_policy_version,
            ip_hash=ip_hash,
        ),
        UserConsent(
            consent_type=ConsentType.AI_PROCESSING.value,
            policy_version=settings.ai_processing_policy_version,
            ip_hash=ip_hash,
        ),
    ]
    if payload.allow_public_certificate_name:
        consents.append(
            UserConsent(
                consent_type=ConsentType.PUBLIC_CERTIFICATE_NAME.value,
                policy_version=settings.privacy_policy_version,
                ip_hash=ip_hash,
            )
        )

    user.consents = consents
    db.add(user)
    try:
        db.flush()
        user.profile = Profile(user_id=user.id, slug=make_slug(db, user.full_name, user.id))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AuthDomainError("Já existe uma conta cadastrada com este e-mail.", status_code=409) from exc

    loaded_user = load_user(db, user.id)
    assert loaded_user is not None
    return loaded_user, _build_tokens(loaded_user)


def authenticate_user(db: Session, payload: LoginRequest) -> tuple[User, dict[str, str]]:
    normalized_email = payload.email.strip().lower()
    user = db.scalar(
        select(User)
        .options(selectinload(User.consents), selectinload(User.profile))
        .where(User.email == normalized_email)
    )
    if not user:
        verify_dummy_password(payload.password)
        raise AuthDomainError("E-mail ou senha inválidos.", status_code=401)
    if not verify_password(payload.password, user.password_hash):
        raise AuthDomainError("E-mail ou senha inválidos.", status_code=401)

    if user.status != UserStatus.ACTIVE.value:
        raise AuthDomainError("Esta conta não está ativa.", status_code=403)

    return user, _build_tokens(user)


def refresh_user_tokens(db: Session, refresh_token: str) -> dict[str, str]:
    try:
        claims = decode_token(refresh_token, expected_type="refresh")
    except TokenError as exc:
        raise AuthDomainError(str(exc), status_code=401) from exc

    user = db.scalar(select(User).where(User.id == claims["sub"]))
    if not user or user.status != UserStatus.ACTIVE.value:
        raise AuthDomainError("Usuário não encontrado ou inativo.", status_code=401)
    if int(claims.get("ver") or 0) != _token_version(user):
        raise AuthDomainError("Sessão encerrada. Entre de novo.", status_code=401)

    return _build_tokens(user)


def load_user(db: Session, user_id: str) -> User | None:
    return db.scalar(
        select(User)
        .options(selectinload(User.consents), selectinload(User.profile))
        .where(User.id == user_id)
    )


def public_name_allowed(user: User) -> bool:
    rows = [item for item in (user.consents or []) if item.consent_type == ConsentType.PUBLIC_CERTIFICATE_NAME.value]
    if not rows:
        return False
    latest = max(rows, key=lambda item: item.accepted_at)
    return latest.revoked_at is None


def update_profile(db: Session, user: User, payload: UpdateProfileRequest) -> User:
    user.full_name = payload.full_name
    db.add(user)
    db.commit()
    loaded = load_user(db, user.id)
    assert loaded is not None
    return loaded


def change_password(db: Session, user: User, payload: ChangePasswordRequest) -> dict[str, str]:
    if not verify_password(payload.current_password, user.password_hash):
        raise AuthDomainError("A senha atual não confere.", status_code=400)
    if payload.current_password == payload.new_password:
        raise AuthDomainError("A senha nova precisa ser diferente da atual.", status_code=400)
    user.password_hash = hash_password(payload.new_password)
    user.token_version = _token_version(user) + 1
    db.add(user)
    db.commit()
    db.refresh(user)
    return _build_tokens(user)


def update_public_name_consent(
    db: Session,
    user: User,
    payload: UpdateConsentsRequest,
    client_ip: str | None = None,
) -> User:
    settings = get_settings()
    active = [
        item
        for item in (user.consents or [])
        if item.consent_type == ConsentType.PUBLIC_CERTIFICATE_NAME.value and item.revoked_at is None
    ]
    if payload.allow_public_certificate_name:
        if not active:
            user.consents.append(
                UserConsent(
                    consent_type=ConsentType.PUBLIC_CERTIFICATE_NAME.value,
                    policy_version=settings.privacy_policy_version,
                    ip_hash=hash_ip_address(client_ip, salt=settings.jwt_secret_key),
                )
            )
            db.add(user)
    else:
        now = utc_now()
        for item in active:
            item.revoked_at = now
            db.add(item)
    db.commit()
    loaded = load_user(db, user.id)
    assert loaded is not None
    return loaded
