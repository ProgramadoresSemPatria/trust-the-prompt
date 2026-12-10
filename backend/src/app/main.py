from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config.settings import get_settings
from src.modules.assessments.api.router import notifications_router, verify_router
from src.modules.assessments.api.router import router as assessments_router
from src.modules.assessments.domain import models as _assessments_models  # noqa: F401
from src.modules.identity_auth.api.router import router as identity_router
from src.modules.identity_auth.domain import models as _auth_models  # noqa: F401
from src.modules.study_path.api.router import router as study_router
from src.modules.study_path.application.catalog import seed_content_catalog
from src.modules.study_path.domain import models as _study_models  # noqa: F401
from src.modules.tracks_catalog.api.router import router as tracks_router
from src.modules.tracks_catalog.application.seed import seed_tracks_catalog
from src.modules.tracks_catalog.domain import models as _tracks_models  # noqa: F401
from src.platform.database.base import Base
from src.platform.database.session import SessionLocal, engine


def _ensure_plan_columns() -> None:
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    if "users" not in inspector.get_table_names():
        return
    columns = {item["name"] for item in inspector.get_columns("users")}
    statements = []
    if "plan" not in columns:
        statements.append("ALTER TABLE users ADD COLUMN plan VARCHAR(32) NOT NULL DEFAULT 'free'")
    if "plan_interval" not in columns:
        statements.append("ALTER TABLE users ADD COLUMN plan_interval VARCHAR(16) NOT NULL DEFAULT ''")
    if "plan_renews_at" not in columns:
        statements.append("ALTER TABLE users ADD COLUMN plan_renews_at DATETIME")
    if not statements:
        return
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))


def _ensure_certificate_notification_columns() -> None:
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    if "certificates" not in inspector.get_table_names():
        return
    columns = {item["name"] for item in inspector.get_columns("certificates")}
    statements = []
    if "notified_30d_at" not in columns:
        statements.append("ALTER TABLE certificates ADD COLUMN notified_30d_at DATETIME")
    if "notified_7d_at" not in columns:
        statements.append("ALTER TABLE certificates ADD COLUMN notified_7d_at DATETIME")
    if not statements:
        return
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))


def _ensure_kyc_columns() -> None:
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    if "users" not in inspector.get_table_names():
        return
    columns = {item["name"] for item in inspector.get_columns("users")}
    statements = []
    if "kyc_status" not in columns:
        statements.append("ALTER TABLE users ADD COLUMN kyc_status VARCHAR(24) NOT NULL DEFAULT 'unverified'")
    if "kyc_session_id" not in columns:
        statements.append("ALTER TABLE users ADD COLUMN kyc_session_id VARCHAR(128) NOT NULL DEFAULT ''")
    if "kyc_verified_at" not in columns:
        statements.append("ALTER TABLE users ADD COLUMN kyc_verified_at DATETIME")
    if "kyc_commitment" not in columns:
        statements.append("ALTER TABLE users ADD COLUMN kyc_commitment VARCHAR(128) NOT NULL DEFAULT ''")
    if not statements:
        return
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))


def init_database() -> None:
    """Cria tabelas (em desenvolvimento) e garante o seed das 3 trilhas profissionais."""
    Base.metadata.create_all(bind=engine)
    _ensure_plan_columns()
    _ensure_certificate_notification_columns()
    _ensure_kyc_columns()
    with SessionLocal() as db:
        seed_tracks_catalog(db)
        seed_content_catalog(db)


def create_app(run_init_db: bool = True) -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if run_init_db:
            init_database()
        yield

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description=(
            "API Backend da plataforma Trust the Prompt para avaliação técnica por trilhas, "
            "análise assistida por LLMs e certificação digital verificável."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=r"https://.*\.vercel\.app",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["Sistema"])
    def healthcheck() -> dict[str, str]:
        return {
            "status": "ok",
            "service": settings.app_name,
            "environment": settings.app_env,
        }

    app.include_router(identity_router, prefix=settings.api_v1_prefix)
    app.include_router(tracks_router, prefix=settings.api_v1_prefix)
    app.include_router(assessments_router, prefix=settings.api_v1_prefix)
    app.include_router(verify_router, prefix=settings.api_v1_prefix)
    app.include_router(notifications_router, prefix=settings.api_v1_prefix)
    app.include_router(study_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
