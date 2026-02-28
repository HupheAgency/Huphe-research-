# Local-First Research & Document Generator

**Intern reclamebureau-platform** voor het genereren van briefings, campagnedocumenten en onderbouwingen op basis van lokaal opgeslagen research — volledig local-first, geen datalekken.

---

## Architectuur

```
┌──────────────────────────────────────────────────────────────┐
│ Internal Network (no internet)                               │
│                                                              │
│  UI (React) → API (FastAPI) → Ingest Worker → Postgres      │
│                          ↘               → Qdrant (vectors) │
│                           Redis ──────────────────────────── │
└──────────────────────────────────────────────────────────────┘
                    ↑ sanitized claims only
┌──────────────────────────────────────────────────────────────┐
│ Research Worker (ISOLATED — internet access, no local DB)    │
│  Web Search → Redact → Strip injections → LLM fact-check     │
└──────────────────────────────────────────────────────────────┘
```

### Services

| Service | Beschrijving | Netwerk |
|---------|-------------|---------|
| `api` | FastAPI backend — auth, RBAC, RAG, orchestratie | local_net + db_net |
| `ingest_worker` | Celery worker — parse/chunk/embed lokale documenten | local_net + db_net |
| `research_worker` | Celery worker — web research + fact-check (geïsoleerd) | research_net + local_net (Redis only) |
| `postgres` | Metadata + full-text + vector index (pgvector) | db_net |
| `qdrant` | Vector database voor semantisch zoeken | db_net |
| `redis` | Celery broker + result backend | local_net |
| `ui` | React frontend + nginx reverse proxy | local_net |

---

## Snelstart

### 1. Vereisten
- Docker + Docker Compose v2
- 8 GB RAM aanbevolen (embedding model: 1+ GB)

### 2. Configuratie

```bash
cp .env.example .env
# Vul alle CHANGE_ME waarden in:
# - POSTGRES_PASSWORD
# - REDIS_PASSWORD
# - JWT_SECRET_KEY (min 32 tekens)
# - ANTHROPIC_API_KEY
# - QDRANT_API_KEY
# - SEARCH_API_KEY (Brave Search API)
```

### 3. Starten

```bash
make up
# of: docker compose up -d --build
```

Wacht tot alle services healthy zijn:
```bash
docker compose ps
```

### 4. Admin user aanmaken

```bash
make create-admin
# Standaard: admin@agency.nl / ChangeMe123!
# Pas wachtwoord direct aan na eerste login!
```

### 5. Toegang

- **UI:** http://localhost:3000
- **API docs:** http://localhost:8000/api/docs

---

## Gebruik

### Document uploaden (Ingest)

1. Ga naar **Upload** in de UI
2. Selecteer een PDF/DOCX/PPTX/TXT bestand
3. Voeg metadata toe: titel, auteur, klant, categorie, datum
4. Klik "Upload & verwerk" — het systeem parsert, chunked en embedt het document

### Documenten genereren (Local Mode)

1. Ga naar **Genereer**
2. Kies een template (Campagne Briefing, Concept Richtingen, etc.)
3. Formuleer je opdracht (bijv. "Maak een briefing voor merk X, doelgroep Y")
4. Klik "Genereer" — het systeem zoekt relevante lokale bronnen en genereert het document
5. Elke claim is onderbouwd met een bronverwijzing [Bron: Titel, p.X]

### Fact-checking (External Research)

1. Ga naar **Fact-check**
2. Voer claims in (één per regel)
3. Claims worden automatisch geanonimiseerd voor externe verwerking
4. Het systeem zoekt web-bewijs en geeft per claim: status, confidence, bronnen

---

## Rollen & Rechten

| Rol | Uploaden | Zoeken | Genereren | Fact-check | Gebruikersbeheer |
|-----|---------|--------|-----------|------------|-----------------|
| `admin` | ✓ | ✓ | ✓ | ✓ | ✓ |
| `strateeg` | ✓ | ✓ | ✓ | ✓ | ✗ |
| `account` | ✓ | ✓ | ✓ (klant_presentatie) | ✗ | ✗ |
| `creatief` | ✗ | ✓ | ✓ (concept_richtingen) | ✗ | ✗ |
| `researcher` | ✗ | ✓ | ✗ | ✓ | ✗ |

**Team-isolatie:** Gebruikers kunnen alleen data inzien van hun eigen team. Admins hebben toegang tot alle teams.

---

## API Endpoints

| Method | Endpoint | Beschrijving |
|--------|----------|-------------|
| `POST` | `/api/auth/token` | Inloggen (JWT) |
| `POST` | `/api/auth/users` | Gebruiker aanmaken (admin only) |
| `GET` | `/api/auth/me` | Huidige gebruiker |
| `POST` | `/api/ingest/` | Document uploaden |
| `GET` | `/api/ingest/sources` | Lijst van bronnen |
| `GET` | `/api/ingest/jobs/{id}` | Ingest job status |
| `DELETE` | `/api/ingest/sources/{id}` | Bron verwijderen |
| `POST` | `/api/search/local` | Zoeken in lokale KB |
| `POST` | `/api/generate/local` | Document genereren (Local Mode) |
| `GET` | `/api/generate/documents/{id}` | Document ophalen |
| `GET` | `/api/documents/` | Lijst van documenten |
| `POST` | `/api/research/external` | Extern onderzoek starten |
| `GET` | `/api/research/jobs/{id}` | Research job status |
| `POST` | `/api/factcheck/` | Claims fact-checken |

---

## Templates

### Campagne Briefing
Inclusief: Context & Probleem, Doelgroep, Gedragsinzicht, Propositie, RTB's, Tone-of-Voice, Kanalen, 3 Creatieve Richtingen, KPI's, Bronnenlijst.

### Concept Richtingen
Inclusief: Doel & Inzicht, 3 uitgewerkte richtingen, onderbouwing uit onderzoek.

### Klant Presentatie
Inclusief: Executive Summary, Situatie, Advies, Bewijs, Next Steps.

---

## Veiligheid

### Local Mode garanties
- ✅ Geen internet egress (Docker `internal: true` network)
- ✅ Embedding model draait volledig lokaal (BAAI/bge-m3)
- ✅ Bronbestanden verlaten de omgeving nooit
- ✅ Elke claim heeft minimaal 1 lokale bronverwijzing
- ✅ Ontbrekende informatie → expliciet lacune-melding (geen hallucinatie)

### External Research garanties
- ✅ Research worker heeft **geen toegang** tot lokale database of bestanden
- ✅ Claims worden tweemaal geredigeerd (API + worker) voor dispatch
- ✅ Webcontent wordt gezuiverd van prompt-injection patronen
- ✅ Web snippets gecacht met datum/URL voor reproduceerbaarheid

### Data & Privacy
- ✅ Audit log bevat geen ruwe bron- of queryinhoud (alleen hashes)
- ✅ Logs: alleen metadata + hash IDs
- ✅ Team-isolatie voorkomt cross-client datalekken
- ✅ Anthropic API: no-training beleid (API usage)

---

## Tests uitvoeren

```bash
# Alle tests
make test

# Unit tests
make test-unit

# Security tests
make test-security
```

---

## Productie-overwegingen

1. **TLS:** Stel een reverse proxy in (bijv. nginx + Let's Encrypt of intern CA) voor HTTPS
2. **Encryptie at rest:** Gebruik encrypted Docker volumes of luks-encryption voor file_store
3. **Redis TLS:** Activeer TLS op Redis voor versleuteld Celery transport
4. **Backup:** Stel regelmatige Postgres dumps in (pg_dump) voor disaster recovery
5. **Secrets management:** Gebruik HashiCorp Vault of Kubernetes Secrets (geen .env in productie)
6. **OIDC:** Vervang JWT lokale auth door OIDC (Google Workspace) voor centraal gebruikersbeheer

---

## Threat Model

Zie [docs/threat-model.md](docs/threat-model.md) voor een volledig overzicht van bedreigingen en mitigaties.

## Data Flow

Zie [docs/dataflow.md](docs/dataflow.md) voor gedetailleerde dataflow-diagrammen per use case.
