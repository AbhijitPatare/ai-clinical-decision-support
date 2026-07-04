# AI Clinical Decision Support Platform

A RAG-powered backend that analyzes medical reports and generates **explainable,
citation-backed clinical recommendations**. Built to demonstrate production-style
patterns for healthcare AI systems: OCR ingestion, vector search, grounded LLM
generation, RBAC, and full audit logging.

> ⚠️ **Disclaimer:** This is a portfolio/demo project, not a certified medical
> device. It is not intended for use in real clinical decision-making.

## Architecture

```
                 ┌─────────────┐
   Upload PDF/   │   FastAPI    │
   Image Report ─▶   Backend   │
                 └──────┬──────┘
                        │
          ┌─────────────┼──────────────┐
          ▼             ▼              ▼
     ┌─────────┐  ┌────────────┐  ┌──────────┐
     │  OCR    │  │  Postgres  │  │  Qdrant  │
     │(Tesseract)│  │ (metadata, │  │ (vector  │
     │         │  │  users,    │  │  search) │
     │         │  │  audit log)│  │          │
     └────┬────┘  └────────────┘  └────┬─────┘
          │                            │
          ▼                            ▼
     Extracted text ──chunk+embed──▶ Indexed vectors
                                        │
                                        ▼
                              ┌───────────────────┐
                              │  RAG + OpenAI LLM   │
                              │  → Explainable      │
                              │    Recommendation   │
                              │    (with citations)  │
                              └───────────────────┘
```

**Flow:** upload report → OCR extracts text → text is chunked & embedded →
embeddings stored in Qdrant scoped to the patient → clinician asks a question →
relevant chunks retrieved → LLM generates a recommendation grounded in those
chunks, with an explanation referencing exactly which excerpt supported each
point → stored in Postgres → every step is audit-logged.

## Tech Stack

| Layer | Technology |
|---|---|
| API framework | FastAPI (async) |
| Database | PostgreSQL + SQLAlchemy (async) + Alembic migrations |
| Vector store | Qdrant |
| LLM / embeddings | OpenAI (`gpt-4o-mini`, `text-embedding-3-small`) via LangChain |
| OCR | Tesseract (`pytesseract`) + `pdf2image` |
| Auth | JWT (access + refresh tokens), bcrypt password hashing |
| Authorization | Role-Based Access Control (Admin / Clinician / Nurse / Auditor) |
| Audit | Structured audit log (DB table + rotating log file) |
| Containerization | Docker + Docker Compose |

## Project Structure

```
app/
├── api/
│   ├── deps.py            # auth + RBAC dependencies
│   └── routes/            # auth, patients, reports, audit
├── core/                  # config, security (JWT/hash), RBAC, logging
├── db/                    # async SQLAlchemy session/engine
├── models/                # ORM models (User, Patient, MedicalReport, ...)
├── schemas/                # Pydantic request/response models
├── services/               # ocr_service, vector_store_service, rag_service, audit_service
└── main.py                 # app entrypoint
alembic/                    # DB migrations
docker/Dockerfile
docker-compose.yml
scripts/seed_admin.py       # creates a first admin login
tests/
```

## Getting Started (Docker — recommended)

1. **Clone and configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set at minimum:
   - `SECRET_KEY` — generate with `openssl rand -hex 32`
   - `OPENAI_API_KEY` — your OpenAI API key
   - `POSTGRES_PASSWORD` — any secure password

2. **Start everything (Postgres, Qdrant, API):**
   ```bash
   docker compose up --build
   ```
   This builds the app image, runs Alembic migrations automatically, and
   starts the API at `http://localhost:8000`.

3. **Seed an admin user** (in a new terminal, while the stack is running):
   ```bash
   docker compose exec app python -m scripts.seed_admin
   ```
   Logs in as `admin@clinicalplatform.local` / `ChangeMe123!` — change this
   password after first login in a real deployment.

4. **Explore the API docs:**
   Open `http://localhost:8000/docs` for interactive Swagger UI.

## Example Workflow

```bash
# 1. Log in
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@clinicalplatform.local", "password": "ChangeMe123!"}'
# -> { "access_token": "...", "refresh_token": "..." }

# 2. Create a patient
curl -X POST http://localhost:8000/api/v1/patients \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"medical_record_number": "MRN-001", "full_name": "Jane Doe", "date_of_birth": "1985-04-12", "sex": "female"}'

# 3. Upload a medical report (PDF or image)
curl -X POST "http://localhost:8000/api/v1/reports/upload?patient_id=<patient_id>" \
  -H "Authorization: Bearer <access_token>" \
  -F "file=@./sample_lab_report.pdf"
# OCR + indexing runs in the background — poll GET /reports/{id} until status == "indexed"

# 4. Ask a clinical question grounded in that patient's reports
curl -X POST http://localhost:8000/api/v1/reports/<report_id>/recommend \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"query": "Are there any abnormal lab values that need follow-up?", "top_k": 5}'
```

## Running Locally Without Docker

Requires Python 3.11+, a local Postgres instance, a local Qdrant instance,
and Tesseract + Poppler installed on your system (`apt install tesseract-ocr poppler-utils`
on Debian/Ubuntu, `brew install tesseract poppler` on macOS).

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # edit DATABASE_URL, QDRANT_HOST=localhost, etc.
alembic upgrade head
uvicorn app.main:app --reload
```

## Running Tests

```bash
pytest
```

## Security & Compliance Notes

- Passwords are hashed with bcrypt; never stored in plaintext.
- JWT access tokens are short-lived (30 min default); refresh tokens rotate.
- RBAC enforced per-endpoint via `require_permission(...)` dependency — see `app/core/rbac.py`.
- Every create/update/delete on patients, reports, and recommendations, plus every
  login attempt, is written to the `audit_logs` table and to `logs/audit.log`.
- Recommendations always include their source citations and a confidence score,
  so output is explainable rather than an opaque model response — this directly
  supports clinical and regulatory review.

## Resume Bullet Mapping

This repo was built to back the following resume bullets with a real, runnable
codebase:

- RAG pipeline → `app/services/rag_service.py`, `app/services/vector_store_service.py`
- FastAPI REST APIs → `app/api/routes/`
- OCR + vector search + LLM integration → `app/services/ocr_service.py`, `vector_store_service.py`, `rag_service.py`
- JWT auth, RBAC, audit logging → `app/core/security.py`, `app/core/rbac.py`, `app/services/audit_service.py`
- Dockerized, cloud-ready deployment → `docker/Dockerfile`, `docker-compose.yml`
