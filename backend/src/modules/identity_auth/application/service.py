from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from src.config.settings import get_settings
from src.modules.identity_auth.api.schemas import LoginRequest, RegisterRequest
from src.modules.identity_auth.domain.models import ConsentType, User, UserConsent, UserRole, UserStatus
from src.platform.security.jwt import TokenError, create_access_token, create_refresh_token, decode_token
from src.platform.security.password import hash_ip_address, hash_password, verify_password


class AuthDomainError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _build_tokens(user: User) -> dict[str, str]:
    return {
        "access_token": create_access_token(user_id=user.id, role=user.role),
        "refresh_token": create_refresh_token(user_id=user.id, role=user.role),
        "token_type": "bearer",
    }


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
    db.commit()

    loaded_user = db.scalar(
        select(User).options(selectinload(User.consents)).where(User.id == user.id)
    )
    assert loaded_user is not None
    return loaded_user, _build_tokens(loaded_user)


def authenticate_user(db: Session, payload: LoginRequest) -> tuple[User, dict[str, str]]:
    normalized_email = payload.email.strip().lower()
    user = db.scalar(
        select(User).options(selectinload(User.consents)).where(User.email == normalized_email)
    )
    if not user or not verify_password(payload.password, user.password_hash):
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

    return _build_tokens(user)
