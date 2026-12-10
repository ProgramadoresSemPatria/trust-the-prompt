import re
from datetime import datetime
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _non_blank_password(value: str) -> str:
    if not value.strip():
        raise ValueError("A senha não pode conter apenas espaços em branco.")
    return value


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    password_confirm: str | None = Field(default=None, max_length=128)
    accept_terms: bool
    accept_privacy_lgpd: bool
    accept_ai_processing: bool
    allow_public_certificate_name: bool = True
    captcha_token: str | None = Field(default=None, max_length=2048)

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Informe um nome válido com ao menos 2 caracteres.")
        return cleaned

    @field_validator("password")
    @classmethod
    def password_not_blank(cls, value: str) -> str:
        return _non_blank_password(value)

    @field_validator("accept_terms", "accept_privacy_lgpd", "accept_ai_processing")
    @classmethod
    def must_be_accepted(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Os consentimentos obrigatórios de Termos, LGPD e Uso de IA devem ser aceitos.")
        return value

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password_confirm is not None and self.password_confirm != self.password:
            raise ValueError("As senhas não conferem.")
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class ConsentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    consent_type: str
    policy_version: str
    accepted_at: datetime
    revoked_at: datetime | None


class CardResponse(BaseModel):
    slug: str
    headline: str = ""
    github: str = ""
    linkedin: str = ""
    contact_email: str = ""
    is_public: bool = False
    show_contact: bool = False
    has_avatar: bool = False
    has_cv: bool = False


class CertificateStat(BaseModel):
    id: str
    track: str
    level: str | None = None
    score: float | None = None


class PublicCertificateStat(CertificateStat):
    issued_at: datetime | None = None
    valid_until: datetime | None = None
    status: Literal["valid", "expired"]


class StatsResponse(BaseModel):
    completed: int = 0
    average: float | None = None
    highest: float | None = None
    lowest: float | None = None
    certificates: list[CertificateStat] = Field(default_factory=list)


class PublicStatsResponse(BaseModel):
    completed: int = 0
    average: float | None = None
    highest: float | None = None
    lowest: float | None = None
    certificates: list[PublicCertificateStat] = Field(default_factory=list)


class ExpiringCertificateAlert(BaseModel):
    certificate_id: str
    track: str
    milestone_days: int
    days_remaining: int
    expires_at: datetime
    title: str
    message: str


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    email: EmailStr
    role: str
    status: str
    created_at: datetime
    joined_at: datetime | None = None
    consents: list[ConsentResponse]
    card: CardResponse | None = None
    stats: StatsResponse | None = None
    plan: str = "free"
    plan_label: str = "Free"
    plan_interval: str = ""
    plan_renews_at: datetime | None = None
    wait_days: int = 30
    has_study_path: bool = False
    kyc_status: str = "unverified"
    kyc_verified: bool = False
    expiring_certificates: list[ExpiringCertificateAlert] = Field(default_factory=list)


class KycStartResponse(BaseModel):
    session_id: str
    verification_url: str
    kyc_status: str


class CheckoutPlanRequest(BaseModel):
    interval: str = Field(min_length=4, max_length=8)
    method: str = Field(min_length=3, max_length=16)

    @field_validator("interval", "method")
    @classmethod
    def strip_choice(cls, value: str) -> str:
        return value.strip().lower()


class RankingEntry(BaseModel):
    slug: str
    name: str
    headline: str = ""
    has_avatar: bool = False
    initials: str = "?"
    highest: float
    average: float | None = None
    completed: int = 0
    level: str | None = None


class RankingResponse(BaseModel):
    track: str = "fullstack"
    ranked: int = 0
    completed: int = 0
    pending: int = 0
    entries: list[RankingEntry] = Field(default_factory=list)


class PublicProfileResponse(BaseModel):
    slug: str
    name: str
    headline: str = ""
    github: str = ""
    linkedin: str = ""
    contact_email: str = ""
    show_contact: bool = False
    has_avatar: bool = False
    has_cv: bool = False
    joined_at: datetime
    stats: PublicStatsResponse


class UpdateCardRequest(BaseModel):
    headline: str = Field(default="", max_length=400)
    github: str = Field(default="", max_length=255)
    linkedin: str = Field(default="", max_length=255)
    contact_email: str = Field(default="", max_length=255)
    slug: str = Field(min_length=3, max_length=40)
    is_public: bool = False
    show_contact: bool = False

    @field_validator("headline", "github", "linkedin", "contact_email", "slug")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("slug")
    @classmethod
    def valid_slug(cls, value: str) -> str:
        slug = value.lower()
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            raise ValueError("Use letras minúsculas, números e hífen.")
        return slug

    @field_validator("contact_email")
    @classmethod
    def optional_email(cls, value: str) -> str:
        if not value:
            return ""
        if not EMAIL_RE.fullmatch(value):
            raise ValueError("Informe um e-mail de contato válido.")
        return value.lower()

    @field_validator("github")
    @classmethod
    def github_host(cls, value: str) -> str:
        return _social_link(value, {"github.com", "www.github.com"}, "GitHub")

    @field_validator("linkedin")
    @classmethod
    def linkedin_host(cls, value: str) -> str:
        return _social_link(value, {"linkedin.com", "www.linkedin.com"}, "LinkedIn")


def _social_link(value: str, hosts: set[str], label: str) -> str:
    if not value:
        return ""
    raw = value.strip()
    if "://" not in raw:
        if re.fullmatch(r"@?[A-Za-z0-9][A-Za-z0-9\-_/]*", raw):
            return raw.lstrip("@")
        raise ValueError(f"Informe um usuário ou URL de {label}.")
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or host not in hosts:
        raise ValueError(f"Use um endereço de {label}.")
    return raw


class UpdateProfileRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Informe um nome válido com ao menos 2 caracteres.")
        return cleaned


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    new_password_confirm: str | None = Field(default=None, max_length=128)

    @field_validator("new_password")
    @classmethod
    def new_password_not_blank(cls, value: str) -> str:
        return _non_blank_password(value)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password_confirm is not None and self.new_password_confirm != self.new_password:
            raise ValueError("As senhas não conferem.")
        return self


class PasswordChangeResponse(BaseModel):
    saved: bool = True
    tokens: TokenResponse


class UpdateConsentsRequest(BaseModel):
    allow_public_certificate_name: bool


class AuthResponse(BaseModel):
    user: UserProfileResponse
    tokens: TokenResponse
