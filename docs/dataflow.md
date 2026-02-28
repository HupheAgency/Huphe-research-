# Data Flow Diagram — Local-First Research & Document Generator

## 1. System Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           INTERNAL ENVIRONMENT                              │
│                                                                             │
│  ┌──────────┐     ┌─────────────────────────────────────────────┐          │
│  │   User   │────▶│            UI (React/Nginx)                  │          │
│  │(Browser) │     │  :3000  [local_net]                          │          │
│  └──────────┘     └──────────────────┬──────────────────────────┘          │
│                                      │ HTTPS (internal)                     │
│                   ┌──────────────────▼──────────────────────────┐          │
│                   │           API Backend (FastAPI)              │          │
│                   │  :8000  [local_net + db_net]                 │          │
│                   │  • JWT Auth • RBAC • Audit Logging           │          │
│                   │  • No internet egress (ALLOW_EGRESS=false)   │          │
│                   └────────────┬──────────────┬──────────────────┘          │
│                                │              │                             │
│              ┌─────────────────▼──┐    ┌──────▼──────────────────┐        │
│              │   Redis (Celery)   │    │  Postgres + Qdrant      │        │
│              │  [local_net]       │    │  [db_net]               │        │
│              │  broker + results  │    │  metadata + vectors     │        │
│              └────┬───────────────┘    └─────────────────────────┘        │
│                   │                                                         │
│          ┌────────▼────────┐                                               │
│          │  Ingest Worker  │  [local_net + db_net]                         │
│          │  • Parse docs   │  NO internet egress                           │
│          │  • Chunk text   │                                               │
│          │  • Embed local  │◀─── File Store (volume)                      │
│          │  • Store Qdrant │                                               │
│          └─────────────────┘                                               │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘

                           ┌─────────────────────┐
                           │  Research Worker     │  [research_net + local_net]
                           │  ISOLATED SANDBOX    │
                           │  • No local DB       │─────────────▶ INTERNET
                           │  • No file store     │              (web search)
                           │  • Redact input      │
                           │  • Strip injections  │
                           │  • Return verdicts   │
                           │    via Redis only     │
                           └─────────────────────┘
```

---

## 2. Local Mode — Document Generation Flow

```
User                  API                KB Service           Generation Service
 │                     │                      │                       │
 │  POST /generate     │                      │                       │
 │  /local             │                      │                       │
 ├────────────────────▶│                      │                       │
 │                     │  1. Auth + RBAC       │                       │
 │                     │  2. Team scope        │                       │
 │                     ├─────────────────────▶│                       │
 │                     │     vector_search()   │                       │
 │                     │     (local only,      │                       │
 │                     │      no internet)     │                       │
 │                     │◀─────────────────────┤                       │
 │                     │  top-K chunks         │                       │
 │                     │  with citations       │                       │
 │                     ├──────────────────────────────────────────────▶│
 │                     │                                  generate_document()
 │                     │                                  (Claude API call)
 │                     │                                  • System prompt:
 │                     │                                    "local sources only"
 │                     │                                  • Context: chunk text
 │                     │                                  • No web access
 │                     │◀──────────────────────────────────────────────│
 │                     │  content_md + citations                        │
 │                     │  (warnings if gaps)                            │
 │                     │  5. Persist doc + citations to DB              │
 │                     │  6. Audit log (hash only)                      │
 │◀────────────────────│                                                │
 │  GenerateResponse   │                                                │
 │  • document         │                                                │
 │  • citations        │                                                │
 │  • warnings/gaps    │                                                │
```

**Key invariant:** Local Mode — NO outbound network call except to Anthropic API (configured via ANTHROPIC_API_KEY). The embedding step is fully local (sentence-transformers). The Claude API call sends only: system prompt + retrieved chunk text + user query — NO raw file content, NO internal names (unless present in chunks).

---

## 3. External Research Mode — Fact-Check Flow

```
User              API            Redis Queue     Research Worker       Web
 │                 │                  │                │                │
 │ POST /factcheck │                  │                │                │
 ├────────────────▶│                  │                │                │
 │                 │ 1. Auth + RBAC   │                │                │
 │                 │ 2. Redact claims │                │                │
 │                 │    (layer 1)     │                │                │
 │                 │ 3. Dispatch task │                │                │
 │                 ├─────────────────▶│                │                │
 │                 │                  │ 4. Dequeue     │                │
 │                 │                  ├───────────────▶│                │
 │                 │                  │                │ 5. Redact      │
 │                 │                  │                │    (layer 2)   │
 │                 │                  │                │ 6. strip_PI()  │
 │                 │                  │                │ 7. Search web  │
 │                 │                  │                ├───────────────▶│
 │                 │                  │                │◀───────────────│
 │                 │                  │                │ 8. Fetch pages │
 │                 │                  │                ├───────────────▶│
 │                 │                  │                │◀───────────────│
 │                 │                  │                │ 9. strip_PI()  │
 │                 │                  │                │    on content  │
 │                 │                  │                │10. Factcheck   │
 │                 │                  │                │    via LLM     │
 │                 │                  │                │11. Return via  │
 │                 │                  │◀───────────────│    Redis       │
 │                 │◀─────────────────│                │                │
 │                 │12. Store verdicts│                │                │
 │                 │    + evidence    │                │                │
 │                 │    in Postgres   │                │                │
 │◀────────────────│                  │                │                │
 │ FactCheckResponse│                 │                │                │

SECURITY BOUNDARIES (Research Worker):
  ✗ Cannot access Postgres (no DATABASE_URL)
  ✗ Cannot access Qdrant (no QDRANT_API_KEY, not on db_net)
  ✗ Cannot access file store (volume not mounted)
  ✓ Can access Redis (for receiving tasks + returning results)
  ✓ Can access internet (research_net)
  ✓ Can call Anthropic API (for fact-checking)
```

---

## 4. Ingest Flow

```
User           API          File Store     Redis Queue    Ingest Worker   Postgres   Qdrant
 │              │               │               │               │             │          │
 │ POST /ingest │               │               │               │             │          │
 ├─────────────▶│               │               │               │             │          │
 │              │ 1. Auth/RBAC  │               │               │             │          │
 │              │ 2. Validate   │               │               │             │          │
 │              │    (type/size)│               │               │             │          │
 │              │ 3. SHA-256    │               │               │             │          │
 │              │    dedup      │               │               │             │          │
 │              ├──────────────▶│               │               │             │          │
 │              │ 4. Save file  │               │               │             │          │
 │              │    (UUID name)│               │               │             │          │
 │              │ 5. Create     │               │               │             │          │
 │              │    Source+Job ├──────────────▶│               │             │          │
 │              │ 6. Dispatch   │               │ 7. Dequeue    │             │          │
 │              │               │               ├──────────────▶│             │          │
 │              │               │               │               │ 8. Parse    │          │
 │              │               │               │               │    (PDF/    │          │
 │              │               │               │               │    DOCX/    │          │
 │              │               │               │               │    PPTX)    │          │
 │              │               │               │               │ 9. Chunk    │          │
 │              │               │               │               │10. Embed    │          │
 │              │               │               │               │    (local)  │          │
 │              │               │               │               ├────────────▶│          │
 │              │               │               │               │11. Store   │          │
 │              │               │               │               │   chunks   │          │
 │              │               │               │               ├─────────────────────────▶│
 │              │               │               │               │12. Upsert  │          │
 │              │               │               │               │   vectors  │          │
 │              │               │               │               │13. Update  │          │
 │              │               │               │               │   status   │          │
 │◀─────────────│               │               │               │            │          │
 │ IngestJobOut  │               │               │               │            │          │
 │ (poll for    │               │               │               │            │          │
 │  progress)   │               │               │               │            │          │
```

---

## 5. Data Classification & Handling

| Data Element | Classification | Stored Where | In Logs? | To External API? |
|-------------|----------------|--------------|----------|-----------------|
| Source file content | Confidential | File store (encrypted) | No | No (embedding local) |
| Chunk text | Confidential | Postgres (encrypted) | No | Yes (to Claude, as context) |
| Chunk embeddings | Internal | Qdrant | No | No |
| Query text | Internal | Only as SHA-256 hash in audit_logs | Hash only | Yes (to Claude) |
| Generated document content | Internal | Postgres | No | No (already generated) |
| Web evidence snippets | Internal | Postgres | No | Yes (to Claude for fact-check) |
| Claims for fact-check | Internal | Postgres (hash only) | Hash only | Yes (redacted) to Claude + Search |
| JWT tokens | Secret | Client memory only | No | No |
| User email | Internal | Postgres | Yes (login events) | No |
| Audit log entries | Internal | audit_logs table | - | No |

---

## 6. Network Security Matrix

| From → To | local_net | db_net | research_net | Internet |
|-----------|-----------|--------|--------------|----------|
| **UI** | ✓ | ✗ | ✗ | ✗ |
| **API** | ✓ | ✓ | ✗ | ✗ |
| **Ingest Worker** | ✓ | ✓ | ✗ | ✗ |
| **Research Worker** | ✓(Redis) | ✗ | ✓ | ✓ |
| **Postgres** | ✗ | ✓ | ✗ | ✗ |
| **Qdrant** | ✗ | ✓ | ✗ | ✗ |
| **Redis** | ✓ | ✗ | ✗ | ✗ |
