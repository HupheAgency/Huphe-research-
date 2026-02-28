# Threat Model — Local-First Research & Document Generator

## 1. Assets & Trust Boundaries

| Asset | Classification | Location |
|-------|----------------|----------|
| Internal documents (PDF/DOCX/PPTX) | Confidential | File store (encrypted volume) |
| Knowledge base chunks + embeddings | Confidential | Postgres + Qdrant (internal) |
| LLM-generated documents | Internal | Postgres (internal) |
| Web evidence snapshots | Internal | Postgres (internal) |
| JWT tokens | Secret | Client-side (memory only) |
| API keys (Anthropic, Search) | Secret | .env (never in code) |
| Audit logs | Internal | Audit log file (no raw content) |

**Trust Boundary A:** Internal network (local_net) — fully trusted
**Trust Boundary B:** Internet — UNTRUSTED
**Trust Boundary C:** External LLM providers — PARTIALLY trusted (contractual no-training)

---

## 2. Threat Actors

| Actor | Motivation | Capabilities |
|-------|-----------|--------------|
| External attacker | Data theft, ransomware | Network access, web exploits |
| Malicious web source | Prompt injection via web content | Control web page content |
| Insider (unauthorized) | Access competitor data, exfil | Internal network access |
| LLM provider | Training on data | Process all API inputs |
| Rogue employee | IP theft | Physical/logical internal access |

---

## 3. Threat Scenarios & Mitigations

### T1: Internal documents leak via LLM API
**Threat:** Raw source text is sent to external LLM API → provider stores/trains on it
**Severity:** Critical
**Mitigations:**
- Local Mode: embedding model runs locally (BAAI/bge-m3 via sentence-transformers) — no external calls
- Claude API contract: Anthropic's usage policies include no-training by default for API usage
- Research worker redaction: internal identifiers stripped before any external API call
- External worker has NO access to raw source files or chunk database

### T2: Prompt injection via web content
**Threat:** Malicious web page embeds LLM instructions → manipulates fact-check output
**Severity:** High
**Mitigations:**
- `strip_prompt_injections()` applied to all web-fetched content before LLM processing
- System prompt explicitly instructs LLM to treat web content as "untrusted text"
- LLM output is structured (JSON verdicts) — free-form instruction injection is limited
- Web content snippet capped at 2000 characters

### T3: Cross-team data leakage (RBAC bypass)
**Threat:** User from team_a accesses team_b's confidential documents
**Severity:** High
**Mitigations:**
- Team field on all resources (source, document, web_evidence)
- `require_team_access()` enforced on every retrieval endpoint
- Qdrant vector search filtered by team at query time
- Admin role is the only bypass (explicit + logged)
- All team access decisions are audit-logged

### T4: Network egress from Local Mode
**Threat:** Bug or misconfiguration causes Local Mode to make internet calls
**Severity:** High
**Mitigations:**
- Docker network `local_net` has `internal: true` (Docker-enforced, OS-level)
- Application-level `ALLOW_EGRESS=false` flag checked at startup + logged
- Ingest worker container has no internet-capable network interface
- API container on local_net only (no research_net)

### T5: Research worker accesses local knowledge base
**Threat:** Compromised research worker reads internal documents from Postgres/Qdrant
**Severity:** Critical
**Mitigations:**
- Research worker container is NOT on db_net (Docker network isolation)
- Research worker has no DATABASE_URL, no QDRANT_API_KEY in its environment
- Only receives sanitized claims via Redis queue (no raw document content)
- File store volume NOT mounted in research_worker container
- Tested in `tests/security/test_egress_block.py`

### T6: Audit log contains sensitive source content
**Threat:** Raw query text or source passages stored in logs → accessible to log aggregators
**Severity:** Medium
**Mitigations:**
- Queries are SHA-256 hashed before storage in audit_logs table
- Source text never stored in logs (only metadata + hash IDs)
- `log_action()` API accepts query as plaintext but stores only the hash
- SQL query logging disabled (`echo=False`, SQLAlchemy log level WARNING)

### T7: File upload exploits (malicious document)
**Threat:** Malformed PDF/DOCX triggers parser vulnerability or path traversal
**Severity:** Medium
**Mitigations:**
- Allowed file types whitelist enforced at upload
- Files saved with UUID prefix (not original filename) to prevent path traversal
- File size limited (default 100 MB)
- SHA-256 dedup check before save
- Parsing runs in isolated Celery worker (not in API process)

### T8: JWT token theft
**Threat:** Attacker intercepts JWT → impersonates user
**Severity:** High
**Mitigations:**
- Tokens signed with HS256 + strong secret (min 32 chars)
- Short expiry (8 hours default)
- HTTPS enforced at nginx layer (TLS termination before reaching API)
- Token payload includes role + team (server-side enforcement regardless)

### T9: SQL injection
**Threat:** Malicious input in search/generate endpoints triggers SQL injection
**Severity:** Medium
**Mitigations:**
- All DB queries via SQLAlchemy ORM (parameterized by default)
- Pydantic input validation on all endpoints
- No raw SQL string formatting in application code

### T10: Supply chain attack (dependencies)
**Threat:** Compromised Python package exfiltrates data
**Severity:** Medium
**Mitigations:**
- Requirements pinned to specific versions
- Docker images built from official base images
- Pre-built embedding model baked into Docker image (no runtime downloads)
- Regular dependency audits recommended (`pip audit`)

---

## 4. Residual Risks

| Risk | Likelihood | Impact | Owner |
|------|-----------|--------|-------|
| Zero-day in parsing library | Low | Medium | Dev team — keep deps updated |
| Anthropic API data retention policy change | Low | High | Legal — monitor Anthropic T&C |
| Redis (Celery) message interception | Low | Medium | Ops — TLS on Redis recommended |
| Browser-based token theft (XSS) | Low | High | Dev — CSP headers in nginx |

---

## 5. Security Controls Summary

| Control | Implementation | Location |
|---------|---------------|----------|
| Network isolation | Docker internal networks | docker-compose.yml |
| Authentication | JWT + bcrypt | api/auth/ |
| Authorization | Role + team RBAC | api/auth/rbac.py |
| Input validation | Pydantic schemas | api/models/schemas.py |
| Audit logging (no raw content) | audit_logs table | api/middleware/audit_log.py |
| Prompt injection defense | strip_prompt_injections() | workers/research_worker/redactor.py |
| Data redaction | redact() + redact_claims() | workers/research_worker/redactor.py |
| Local embedding | sentence-transformers (offline) | api/services/embedding_service.py |
| Security headers | nginx config | ui/nginx.conf |
| File upload validation | Extension + size + hash check | api/routers/ingest.py |
| Encryption at rest | Postgres + volume encryption | Ops responsibility |
