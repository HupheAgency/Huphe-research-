-- ============================================================
-- Database Initialization
-- Local-First Research & Document Generator
-- ============================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;  -- for full-text trigram search

-- ============================================================
-- Users & RBAC
-- ============================================================

CREATE TYPE user_role AS ENUM (
    'admin',
    'strateeg',
    'creatief',
    'account',
    'researcher'
);

CREATE TABLE users (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email       TEXT NOT NULL UNIQUE,
    hashed_pw   TEXT NOT NULL,
    full_name   TEXT NOT NULL,
    role        user_role NOT NULL DEFAULT 'researcher',
    team        TEXT,                    -- optional team/client grouping (RBAC)
    is_active   BOOLEAN NOT NULL DEFAULT true,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- Sources (uploaded documents)
-- ============================================================

CREATE TYPE source_type AS ENUM (
    'pdf', 'docx', 'pptx', 'txt', 'md', 'csv', 'web'
);

CREATE TABLE sources (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title           TEXT NOT NULL,
    author          TEXT,
    source_date     DATE,
    client          TEXT,               -- which client/brand this belongs to
    category        TEXT,               -- research | campaign | guideline | learning
    source_type     source_type NOT NULL,
    file_hash       TEXT NOT NULL,      -- SHA-256 of original file (dedup + audit)
    file_path       TEXT,               -- relative path in encrypted file store
    page_count      INTEGER,
    uploaded_by     UUID REFERENCES users(id),
    team            TEXT,               -- RBAC: limits visibility
    ingest_status   TEXT NOT NULL DEFAULT 'pending',  -- pending|processing|done|failed
    ingest_error    TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- Chunks (text fragments from sources)
-- ============================================================

CREATE TABLE chunks (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_id       UUID NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    chunk_index     INTEGER NOT NULL,
    page_number     INTEGER,
    slide_number    INTEGER,
    text            TEXT NOT NULL,
    text_hash       TEXT NOT NULL,      -- SHA-256 (for audit, never log raw text)
    token_count     INTEGER,
    metadata        JSONB NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (source_id, chunk_index)
);

-- Full-text search index on chunks
CREATE INDEX chunks_text_trgm_idx ON chunks USING gin(text gin_trgm_ops);
CREATE INDEX chunks_source_id_idx ON chunks(source_id);

-- ============================================================
-- Generated Documents
-- ============================================================

CREATE TYPE doc_mode AS ENUM ('local', 'external', 'hybrid');
CREATE TYPE doc_template AS ENUM (
    'campagne_briefing',
    'concept_richtingen',
    'klant_presentatie',
    'research_memo',
    'factcheck_rapport',
    'custom'
);

CREATE TABLE generated_documents (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title           TEXT NOT NULL,
    query           TEXT NOT NULL,
    mode            doc_mode NOT NULL,
    template        doc_template NOT NULL DEFAULT 'custom',
    content_md      TEXT NOT NULL,      -- generated Markdown content
    content_hash    TEXT NOT NULL,      -- hash of content for integrity
    created_by      UUID REFERENCES users(id),
    team            TEXT,
    client          TEXT,
    metadata        JSONB NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- Citations (links between doc content and source chunks)
-- ============================================================

CREATE TABLE citations (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id     UUID NOT NULL REFERENCES generated_documents(id) ON DELETE CASCADE,
    chunk_id        UUID REFERENCES chunks(id),         -- local citation
    web_evidence_id UUID,                               -- FK set after web_evidence table
    citation_type   TEXT NOT NULL DEFAULT 'local',      -- local | web
    claim_text      TEXT,               -- the specific claim being supported
    relevance_score FLOAT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- Web Evidence (cached external research results)
-- ============================================================

CREATE TABLE web_evidence (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    url             TEXT NOT NULL,
    title           TEXT,
    retrieved_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    content_snippet TEXT NOT NULL,      -- max 2000 chars (cached snapshot)
    full_content    TEXT,               -- optional longer cache
    domain          TEXT,
    claim_query     TEXT,               -- the claim/question this was retrieved for
    source_hash     TEXT NOT NULL,      -- hash of url+retrieved_at for dedup
    team            TEXT,               -- RBAC
    created_by      UUID REFERENCES users(id)
);

ALTER TABLE citations ADD CONSTRAINT citations_web_evidence_fk
    FOREIGN KEY (web_evidence_id) REFERENCES web_evidence(id);

-- ============================================================
-- Fact-Check Results
-- ============================================================

CREATE TYPE verdict_status AS ENUM (
    'supported',
    'partially_supported',
    'disputed',
    'not_found'
);

CREATE TABLE factcheck_results (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id     UUID REFERENCES generated_documents(id),
    claim_text      TEXT NOT NULL,
    claim_hash      TEXT NOT NULL,      -- hash (never log raw claim in audit)
    status          verdict_status NOT NULL,
    confidence      INTEGER NOT NULL CHECK (confidence BETWEEN 0 AND 100),
    rationale       TEXT,
    evidence_ids    UUID[],             -- web_evidence IDs
    created_by      UUID REFERENCES users(id),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- Audit Log (NO raw content — only metadata + hashes)
-- ============================================================

CREATE TYPE audit_action AS ENUM (
    'login', 'logout',
    'upload', 'ingest_complete', 'ingest_failed',
    'search', 'generate', 'factcheck', 'research',
    'view_document', 'view_source',
    'delete_source', 'delete_document',
    'user_created', 'user_role_changed'
);

CREATE TABLE audit_logs (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         UUID REFERENCES users(id),
    action          audit_action NOT NULL,
    resource_type   TEXT,               -- 'source' | 'document' | 'chunk' etc.
    resource_id     UUID,               -- ID of affected resource
    query_hash      TEXT,               -- hash of query (never raw query)
    ip_address      INET,
    user_agent      TEXT,
    metadata        JSONB NOT NULL DEFAULT '{}',   -- non-sensitive metadata only
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX audit_logs_user_id_idx ON audit_logs(user_id);
CREATE INDEX audit_logs_action_idx ON audit_logs(action);
CREATE INDEX audit_logs_created_at_idx ON audit_logs(created_at);

-- ============================================================
-- Ingest Jobs (task tracking)
-- ============================================================

CREATE TABLE ingest_jobs (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_id       UUID NOT NULL REFERENCES sources(id),
    celery_task_id  TEXT,
    status          TEXT NOT NULL DEFAULT 'pending',
    progress        INTEGER DEFAULT 0 CHECK (progress BETWEEN 0 AND 100),
    error_message   TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at    TIMESTAMPTZ
);

-- ============================================================
-- Research Jobs
-- ============================================================

CREATE TABLE research_jobs (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    celery_task_id  TEXT,
    status          TEXT NOT NULL DEFAULT 'pending',
    claims_hash     TEXT NOT NULL,      -- hash of input claims (not raw claims)
    result_doc_id   UUID REFERENCES generated_documents(id),
    created_by      UUID REFERENCES users(id),
    team            TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at    TIMESTAMPTZ
);

-- ============================================================
-- Row-level security helpers (team isolation)
-- Note: Full RLS enforced at application layer for flexibility.
-- ============================================================

CREATE INDEX sources_team_idx ON sources(team);
CREATE INDEX generated_documents_team_idx ON generated_documents(team);
CREATE INDEX web_evidence_team_idx ON web_evidence(team);
