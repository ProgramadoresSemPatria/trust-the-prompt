from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    accept_terms: bool
    accept_privacy_lgpd: bool
    accept_ai_processing: bool
    allow_public_certificate_name: bool = True

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Informe um nome válido com ao menos 2 caracteres.")
        return cleaned

    @field_validator("accept_terms", "accept_privacy_lgpd", "accept_ai_processing")
    @classmethod
    def must_be_accepted(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Os consentimentos obrigatórios de Termos, LGPD e Uso de IA devem ser aceitos.")
        return value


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


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    email: EmailStr
    role: str
    status: str
    created_at: datetime
    consents: list[ConsentResponse]


class AuthResponse(BaseModel):
    user: UserProfileResponse
    tokens: TokenResponse
