from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from src.modules.identity_auth.api.dependencies import get_current_user
from src.modules.identity_auth.api.schemas import (
    AuthResponse,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    UserProfileResponse,
)
from src.modules.identity_auth.application.service import (
    AuthDomainError,
    authenticate_user,
    refresh_user_tokens,
    register_user,
)
from src.modules.identity_auth.domain.models import User
from src.platform.database.session import get_db

router = APIRouter(tags=["Identidade e Autenticação"])


@router.post("/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    client_ip = request.client.host if request.client else None
    try:
        user, tokens = register_user(db=db, payload=payload, client_ip=client_ip)
    except AuthDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return AuthResponse(
        user=UserProfileResponse.model_validate(user),
        tokens=TokenResponse(**tokens),
    )


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    try:
        user, tokens = authenticate_user(db=db, payload=payload)
    except AuthDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return AuthResponse(
        user=UserProfileResponse.model_validate(user),
        tokens=TokenResponse(**tokens),
    )


@router.post("/auth/refresh", response_model=TokenResponse)
def refresh(payload: RefreshTokenRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        tokens = refresh_user_tokens(db=db, refresh_token=payload.refresh_token)
    except AuthDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return TokenResponse(**tokens)


@router.get("/me", response_model=UserProfileResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserProfileResponse:
    return UserProfileResponse.model_validate(current_user)
