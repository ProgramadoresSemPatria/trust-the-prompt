-- =====================================================
-- Schema do MVP: Sistema de Certificação com IA
-- Banco: PostgreSQL 13+ (gen_random_uuid() já é nativo)
-- Tabelas: users, consents, profiles, assessments,
--          certificates, reviews
-- =====================================================

-- -----------------------------------------------------
-- 1. users: quem entra no sistema (candidato ou revisor)
-- -----------------------------------------------------
CREATE TABLE users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email         TEXT NOT NULL UNIQUE,                 -- usado no login
    password_hash TEXT NOT NULL,                        -- nunca a senha em si
    role          TEXT NOT NULL
                  CHECK (role IN ('candidate', 'reviewer')),
    name          TEXT NOT NULL,                        -- só aparece no certificado com consentimento
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- -----------------------------------------------------
-- 2. consents: aceite do termo, UM ITEM POR LINHA
--    Revogar = inserir nova linha com accepted = false
--    (a mais recente por user_id + item vale)
-- -----------------------------------------------------
CREATE TABLE consents (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    item          TEXT NOT NULL,                        -- ex.: 'data_collection', 'ai_usage', 'public_certificate'
    accepted      BOOLEAN NOT NULL,
    terms_version TEXT NOT NULL,                        -- versão do termo no momento do aceite
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_consents_user_item ON consents (user_id, item, created_at DESC);

-- -----------------------------------------------------
-- 3. profiles: dados da pessoa (um por candidato)
--    O PDF do currículo NÃO é guardado, só o JSON extraído
-- -----------------------------------------------------
CREATE TABLE profiles (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id           UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    github_username   TEXT,                             -- opcional
    extracted_profile JSONB,                            -- nível, stacks, projetos, lacunas (opcional)
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- -----------------------------------------------------
-- 4. assessments: uma tentativa de avaliação
-- -----------------------------------------------------
CREATE TABLE assessments (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id           UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    track             TEXT NOT NULL
                      CHECK (track IN ('full_stack', 'data_engineer', 'ai_engineer')),
    status            TEXT NOT NULL DEFAULT 'in_progress'
                      CHECK (status IN ('in_progress', 'completed', 'under_review')),
    started_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at       TIMESTAMPTZ,                      -- nulo até terminar
    final_score       NUMERIC(5, 2),                    -- nulo até terminar
    confidence_level  TEXT,                             -- ex.: 'high', 'medium', 'low'
    competency_scores JSONB,                            -- radar: notas por competência e por fase
    session_log       JSONB                             -- registro bruto da sessão (apagar em 90 dias)
);

CREATE INDEX idx_assessments_user ON assessments (user_id);

-- -----------------------------------------------------
-- 5. certificates: documento verificável
--    payload deve ficar EXATAMENTE como foi assinado.
--    Expiração NÃO é gravada: calcula-se com valid_until.
-- -----------------------------------------------------
CREATE TABLE certificates (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),  -- usado em /verify/{id}
    assessment_id UUID NOT NULL UNIQUE REFERENCES assessments(id),
    payload       JSONB NOT NULL,                       -- conteúdo assinado (trilha, nível, radar, limites, versões)
    payload_hash  TEXT NOT NULL,                        -- SHA-256 do payload
    signature     TEXT NOT NULL,                        -- assinatura digital do hash (ex.: Ed25519)
    key_id        TEXT NOT NULL,                        -- qual chave assinou (rotação de chaves)
    issued_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    valid_until   TIMESTAMPTZ NOT NULL,
    status        TEXT NOT NULL DEFAULT 'valid'
                  CHECK (status IN ('valid', 'revoked')),
    revoked_reason TEXT,                                -- motivo geral, sem dados pessoais
    anchor_tx     TEXT                                  -- transação na blockchain (opcional)
);

-- -----------------------------------------------------
-- 6. reviews: revisão humana de uma avaliação
-- -----------------------------------------------------
CREATE TABLE reviews (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assessment_id UUID NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
    reviewer_id   UUID NOT NULL REFERENCES users(id),
    decision      TEXT NOT NULL
                  CHECK (decision IN ('approved', 'adjusted', 'needs_followup')),
    notes         TEXT,                                 -- justificativa do revisor
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_reviews_assessment ON reviews (assessment_id);