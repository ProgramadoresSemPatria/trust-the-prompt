from sqlalchemy import select
from sqlalchemy.orm import Session

from src.modules.tracks_catalog.domain.models import (
    Competency,
    Rubric,
    StageType,
    Track,
    TrackScoringPolicy,
)


def _standard_rubrics_for_track(track_name: str, core_code: str, ai_code: str) -> list[dict]:
    """Cria rubricas versionadas (0-4) com critérios objetivos para evitar correções subjetivas."""
    return [
        {
            "stage_type": StageType.QUIZ_OPEN.value,
            "version": "1.0",
            "title": f"Rubrica Etapa 1 (Respostas Abertas) — {track_name}",
            "criteria": [
                {
                    "code": "TECHNICAL_ACCURACY",
                    "competency_code": core_code,
                    "weight": 0.6,
                    "description": "Correção técnica da resposta e domínio dos conceitos fundamentais.",
                    "scale": {
                        "0": "Resposta incorreta ou ausente.",
                        "1": "Conceito superficial com erros graves.",
                        "2": "Parcialmente correta, mas omite aspectos essenciais.",
                        "3": "Tecnicamente correta e bem fundamentada.",
                        "4": "Completa, precisa e demonstra profundidade/trade-offs.",
                    },
                },
                {
                    "code": "CLARITY_AND_REASONING",
                    "competency_code": core_code,
                    "weight": 0.4,
                    "description": "Clareza na explicação e encadeamento lógico do raciocínio técnico.",
                    "scale": {
                        "0": "Sem raciocínio identificável.",
                        "1": "Explicação confusa ou contraditória.",
                        "2": "Compreensível, porém genérica.",
                        "3": "Clara, objetiva e consistente.",
                        "4": "Didática, estruturada e exemplificada com precisão.",
                    },
                },
            ],
        },
        {
            "stage_type": StageType.DEBUGGING.value,
            "version": "1.0",
            "title": f"Rubrica Etapa 2 (Debugging) — {track_name}",
            "criteria": [
                {
                    "code": "BUG_IDENTIFICATION",
                    "competency_code": core_code,
                    "weight": 0.25,
                    "description": "Capacidade de identificar a causa raiz do bug e não apenas mascarar sintomas.",
                },
                {
                    "code": "FIX_CORRECTNESS",
                    "competency_code": core_code,
                    "weight": 0.40,
                    "description": "Correção técnica da solução (aceitando soluções alternativas válidas que passem nos testes).",
                },
                {
                    "code": "CODE_QUALITY",
                    "competency_code": core_code,
                    "weight": 0.15,
                    "description": "Organização, legibilidade, tratamento de bordas e boas práticas da linguagem.",
                },
                {
                    "code": "CHANGE_EXPLANATION",
                    "competency_code": core_code,
                    "weight": 0.20,
                    "description": "Capacidade de explicar o que falhava e por que a alteração resolve o problema.",
                },
            ],
        },
        {
            "stage_type": StageType.MINI_PROJECT.value,
            "version": "1.0",
            "title": f"Rubrica Etapa 3 (Mini Projeto com IA) — {track_name}",
            "criteria": [
                {
                    "code": "REQUIREMENTS_AND_DELIVERY",
                    "competency_code": core_code,
                    "weight": 0.25,
                    "description": "Atendimento aos requisitos funcionais e técnicos e resolução do problema proposto.",
                },
                {
                    "code": "ARCHITECTURE_AND_QUALITY",
                    "competency_code": core_code,
                    "weight": 0.25,
                    "description": "Qualidade técnica da implementação, organização e decisões arquiteturais.",
                },
                {
                    "code": "CODE_COMPREHENSION",
                    "competency_code": core_code,
                    "weight": 0.25,
                    "description": "Domínio comprovado sobre o código entregue e coerência entre implementação e relato.",
                },
                {
                    "code": "RESPONSIBLE_AI_USAGE",
                    "competency_code": ai_code,
                    "weight": 0.25,
                    "description": "Uso estratégico e consciente de IA, validação crítica das saídas geradas e identificação de limitações.",
                },
            ],
        },
    ]


SEED_TRACKS = [
    {
        "slug": "fullstack",
        "name": "Fullstack Engineer",
        "description": (
            "Avalia competências de desenvolvimento Frontend e Backend, APIs, bancos de dados, "
            "arquitetura, integração entre sistemas e uso estratégico de IA na engenharia de software."
        ),
        "supported_languages": ["javascript", "typescript", "python", "sql"],
        "certificate_validity_days": 180,
        "competencies": [
            ("FS_PROG_FUND", "Programação e Estruturas", "Fundamentos", "Lógica, estruturas de dados, assincronismo e boas práticas.", True),
            ("FS_FRONTEND", "Frontend e Interface", "Frontend", "Componentização, gerenciamento de estado, acessibilidade e consumo de APIs.", True),
            ("FS_BACKEND_API", "Backend e APIs", "Backend", "Design REST, validação, tratamento de erros, regras de negócio e performance.", True),
            ("FS_DATABASES", "Bancos de Dados", "Dados", "Modelagem relacional, queries, transações, índices e persistência.", True),
            ("FS_INTEGRATION_SEC", "Integração e Segurança", "Arquitetura", "Autenticação, autorização, CORS, proteção de dados e arquitetura web.", True),
            ("FS_AI_WORKFLOW", "Engenharia Assistida por IA", "IA Aplicada", "Uso consciente de IA, revisão crítica de código gerado e validação técnica.", True),
        ],
        "core_code": "FS_BACKEND_API",
        "ai_code": "FS_AI_WORKFLOW",
    },
    {
        "slug": "data",
        "name": "Data Engineer",
        "description": (
            "Avalia conhecimentos em SQL, bancos de dados, modelagem de dados, pipelines ETL/ELT, "
            "processamento, qualidade de dados e aplicação responsável de IA em engenharia de dados."
        ),
        "supported_languages": ["sql", "python"],
        "certificate_validity_days": 180,
        "competencies": [
            ("DE_SQL_OPT", "SQL e Otimização", "Banco de Dados", "Consultas analíticas, window functions, joins complexos e otimização de planos.", True),
            ("DE_DATA_MODELING", "Modelagem de Dados", "Modelagem", "Modelagem relacional, dimensional (Star/Snowflake), normalização e granularidade.", True),
            ("DE_ETL_PIPELINES", "Pipelines e ETL/ELT", "Pipelines", "Ingestão, transformação, idempotência, particionamento e orquestração.", True),
            ("DE_DATA_QUALITY", "Qualidade e Governança", "Qualidade", "Testes de dados, contratos de schema, linhagem, observabilidade e LGPD.", True),
            ("DE_PROCESSING", "Processamento de Dados", "Processamento", "Manipulação eficiente em batch/streaming e boas práticas de armazenamento.", True),
            ("DE_AI_WORKFLOW", "IA em Engenharia de Dados", "IA Aplicada", "Uso crítico de IA para geração/revisão de SQL, pipelines e testes de dados.", True),
        ],
        "core_code": "DE_SQL_OPT",
        "ai_code": "DE_AI_WORKFLOW",
    },
    {
        "slug": "ai",
        "name": "AI Engineer",
        "description": (
            "Avalia fundamentos de IA, integração com modelos e APIs de LLM, engenharia de prompts, "
            "processamento de dados/RAG, avaliação de resultados e construção de soluções confiáveis com IA."
        ),
        "supported_languages": ["python", "javascript"],
        "certificate_validity_days": 180,
        "competencies": [
            ("AI_FUNDAMENTALS", "Fundamentos de IA e LLMs", "Fundamentos", "Limitações de modelos, tokens, contexto, temperatura, embeddings e trade-offs.", True),
            ("AI_LLM_INTEGRATION", "Integração e APIs de IA", "Engenharia", "Abstração de provedores, saídas estruturadas (JSON), retries, fallback e custos.", True),
            ("AI_PROMPT_ENG", "Engenharia de Prompts e Segurança", "Prompts", "Prompts versionados, controle de formato e defesa contra prompt injection.", True),
            ("AI_DATA_RAG", "Dados, Contexto e RAG", "Dados para IA", "Chunking, recuperação semântica, grounding e qualidade do contexto fornecido.", True),
            ("AI_EVAL_OBS", "Avaliação e Observabilidade", "Qualidade", "Métricas de avaliação (evals), consistência, detecção de alucinações e auditoria.", True),
            ("AI_ARCHITECTURE", "Arquitetura de Soluções de IA", "Arquitetura", "Decisão entre regras determinísticas vs. LLM, latência e uso responsável.", True),
        ],
        "core_code": "AI_LLM_INTEGRATION",
        "ai_code": "AI_ARCHITECTURE",
    },
]


def seed_tracks_catalog(db: Session) -> None:
    """Popula as 3 trilhas oficiais, competências, políticas de senioridade e rubricas (idempotente)."""
    for item in SEED_TRACKS:
        track = db.scalar(select(Track).where(Track.slug == item["slug"]))
        if not track:
            track = Track(
                slug=item["slug"],
                name=item["name"],
                description=item["description"],
                supported_languages=item["supported_languages"],
                certificate_validity_days=item["certificate_validity_days"],
                is_active=True,
            )
            db.add(track)
            db.flush()

        existing_comp_codes = {
            row
            for row in db.scalars(select(Competency.code).where(Competency.track_id == track.id)).all()
        }
        competency_weights: dict[str, float] = {}
        weight_each = round(1.0 / len(item["competencies"]), 4)

        for code, name, category, description, is_core in item["competencies"]:
            competency_weights[code] = weight_each
            if code not in existing_comp_codes:
                db.add(
                    Competency(
                        track_id=track.id,
                        code=code,
                        name=name,
                        category=category,
                        description=description,
                        is_core=is_core,
                    )
                )

        existing_policy = db.scalar(
            select(TrackScoringPolicy).where(
                TrackScoringPolicy.track_id == track.id,
                TrackScoringPolicy.version == "1.0",
            )
        )
        if not existing_policy:
            db.add(
                TrackScoringPolicy(
                    track_id=track.id,
                    version="1.0",
                    stage_weights={
                        "stage_1_quiz": 0.20,
                        "stage_2_debugging": 0.35,
                        "stage_3_mini_project": 0.45,
                    },
                    competency_weights=competency_weights,
                    seniority_thresholds={
                        "JUNIOR": 60.0,
                        "PLENO": 75.0,
                        "SENIOR": 88.0,
                    },
                    min_competency_floors={
                        "JUNIOR": {"stage_1_quiz": 55.0, "stage_2_debugging": 50.0, "stage_3_mini_project": 55.0},
                        "PLENO": {"stage_1_quiz": 65.0, "stage_2_debugging": 70.0, "stage_3_mini_project": 72.0},
                        "SENIOR": {"stage_1_quiz": 75.0, "stage_2_debugging": 85.0, "stage_3_mini_project": 85.0},
                    },
                    is_active=True,
                )
            )

        rubrics_data = _standard_rubrics_for_track(
            track_name=item["name"],
            core_code=item["core_code"],
            ai_code=item["ai_code"],
        )
        for r in rubrics_data:
            existing_rubric = db.scalar(
                select(Rubric).where(
                    Rubric.track_id == track.id,
                    Rubric.stage_type == r["stage_type"],
                    Rubric.version == r["version"],
                )
            )
            if not existing_rubric:
                db.add(
                    Rubric(
                        track_id=track.id,
                        stage_type=r["stage_type"],
                        version=r["version"],
                        title=r["title"],
                        criteria=r["criteria"],
                        is_active=True,
                    )
                )

    db.commit()
