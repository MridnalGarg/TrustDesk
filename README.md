# TrustDesk

TrustDesk is a tenant-aware support operations application built with FastAPI,
SQLAlchemy, Alembic, PostgreSQL, and pgvector. It includes customer and order
management, support tickets and activity history, AI ticket triage, knowledge
document extraction and semantic search, evaluation reports, and a Streamlit
support workspace.

## Features

- User registration and login with bearer-token authentication
- Tenant isolation for users, customers, orders, tickets, and knowledge
- Customer and order CRUD-style API operations
- Ticket creation, updates, messages, activity history, and filtering
- Synchronous AI triage with persisted results and evidence
- PDF, DOCX, and text knowledge ingestion with embeddings and semantic search
- Streamlit workspace for sign-in, ticket review, triage, citations, and
  saved evaluation reports
- Alembic migrations and pytest coverage

## Technology

- Python and FastAPI
- SQLAlchemy and PostgreSQL
- pgvector for knowledge embeddings
- PyJWT and password hashing
- OpenAI-compatible LLM APIs
- Sentence Transformers for embeddings
- Streamlit
- Alembic

## Prerequisites

- Windows with PowerShell
- Python 3.10 or newer
- PostgreSQL 14 or newer
- PostgreSQL `pgvector` extension
- Internet access for the first embedding-model download and optional LLM calls

## Quick setup on Windows

Run all project commands from the repository root.

### 1. Clone and enter the project

```powershell
cd G:\Airtribe\Projects\TrustDesk
```

### 2. Create and activate a virtual environment

```powershell
py -3.10 -m venv venv
# or use your installed Python version:
# py -m venv venv

.\venv\Scripts\Activate.ps1
```

If PowerShell prevents activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The first embedding operation downloads
`sentence-transformers/all-MiniLM-L6-v2` unless an existing local cache is
available.

### 4. Create the PostgreSQL database

Create a database and application user. Run this with an administrator account
in `psql`:

```sql
CREATE USER trustdesk_user WITH PASSWORD 'change_this_password';
CREATE DATABASE trustdesk OWNER trustdesk_user;
```

Then enable pgvector in the TrustDesk database:

```sql
\c trustdesk
CREATE EXTENSION IF NOT EXISTS vector;
```

If the `vector` extension is unavailable, install the PostgreSQL-compatible
pgvector package or extension for the exact PostgreSQL version on the server
before running migrations.

### 5. Configure environment variables

Copy the example file:

```powershell
Copy-Item .env.example .env
```

At minimum, set:

```dotenv
DATABASE_URL=postgresql+psycopg://trustdesk_user:change_this_password@localhost:5432/trustdesk
JWT_SECRET_KEY=replace-with-a-long-random-secret
```

Generate a local JWT secret, for example:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Use the generated value for `JWT_SECRET_KEY`.

Optional LLM and knowledge settings are documented in `.env.example`. Ticket
triage requires `LLM_API_KEY` and a working OpenAI-compatible endpoint. When
the key is missing, triage returns `503` and the rest of the application still
works.

| Variable | Purpose |
| --- | --- |
| `LLM_PROVIDER` | LLM adapter provider; currently `openai-compatible` |
| `LLM_API_KEY` | API key for the configured provider |
| `LLM_BASE_URL` | Provider API base URL |
| `LLM_MODEL_NAME` | Model used for triage |
| `LLM_MODEL_VERSION` | Model version label stored with triage results |
| `EMBEDDING_MODEL_NAME` | Sentence Transformer model name |
| `EMBEDDING_DIMENSION` | Embedding dimension; keep as `384` for the default model |
| `KNOWLEDGE_STORAGE_DIR` | Stored knowledge document directory |
| `OCR_LANGUAGE` | OCR language used for scanned PDF pages |

### 6. Apply migrations

```powershell
alembic upgrade head
```

Confirm the migration and database connection:

```powershell
alembic current
python app\db\check_connection.py
```

A successful connection check prints:

```text
Database connection successful: 1
```

### 7. Start the API

```powershell
uvicorn app.main:app --reload
```

API addresses:

- API root: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Health: http://127.0.0.1:8000/health

### 8. Start the Streamlit UI

Open a second PowerShell window, activate the same virtual environment, and
run:

```powershell
cd G:\Airtribe\Projects\TrustDesk
.\venv\Scripts\Activate.ps1
streamlit run streamlit_app.py
```

Open http://localhost:8501.

The Streamlit sidebar has an API base URL setting. It defaults to
`http://127.0.0.1:8000` and can also be supplied through
`TRUSTDESK_API_URL`.

Create a workspace account from the Streamlit sign-in screen, or call
`POST /api/v1/auth/register` first. The account creates a tenant and membership;
the Streamlit workspace then uses a bearer token for all tenant-scoped API calls.

## Streamlit workspace

The UI provides:

- Sign-in and workspace registration
- A ticket queue with status, customer, order, channel, and pagination controls
- Customer and ticket context plus customer and ticket creation
- Ticket activity and message history
- Triage with the latest persisted result
- Grounded triage evidence and separate model/evidence/decision confidence
- Knowledge-base citation lookup
- Editable response-draft templates
- Session-only escalation review decisions
- Saved knowledge retrieval and triage evaluation reports

Escalation review decisions in Streamlit are held in browser session state.
They are not currently persisted or executed by the backend. Draft responses
are templates; the UI does not currently call an LLM to generate draft text.

The Evaluations view reads:

- `app/evals/evaluation_report.json`
- `app/evals/triage_evaluation_report.json`

## Optional development data

To add the stable demo tenant, customer, order, and ticket to an already
migrated database:

```powershell
python app\db\seed.py
```

The seed IDs are fixed for predictable development:

- Tenant: `00000000-0000-0000-0000-000000000001`
- Customer: `00000000-0000-0000-0000-000000000002`
- Order: `00000000-0000-0000-0000-000000000003`
- Ticket: `00000000-0000-0000-0000-000000000004`

The seed script does not create an auth user or tenant membership. Register a
user through the API or Streamlit UI to access tenant data in the workspace.

## API overview

Protected endpoints require:

```text
Authorization: Bearer <access_token>
```

The complete payload, path variable, query parameter, response, and example
reference is maintained in [API_CONTRACTS.md](API_CONTRACTS.md).

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Service health |
| `POST` | `/api/v1/auth/register` | Create a user, tenant, and membership |
| `POST` | `/api/v1/auth/token` | Exchange email/password for a bearer token |
| `GET` | `/api/v1/auth/me` | Get the current membership and user |
| `POST` | `/api/v1/customers` | Create a customer |
| `GET` | `/api/v1/customers` | List customers |
| `GET` | `/api/v1/customers/{customer_id}` | Get a customer |
| `PATCH` | `/api/v1/customers/{customer_id}` | Update a customer |
| `POST` | `/api/v1/orders` | Create an order |
| `GET` | `/api/v1/orders` | List orders |
| `GET` | `/api/v1/orders/{order_id}` | Get an order |
| `POST` | `/api/v1/tickets` | Create a ticket |
| `GET` | `/api/v1/tickets` | List/filter tickets |
| `GET` | `/api/v1/tickets/{ticket_id}` | Get a ticket |
| `PATCH` | `/api/v1/tickets/{ticket_id}` | Update a ticket |
| `GET` | `/api/v1/tickets/{ticket_id}/history` | Get ticket activity |
| `POST` | `/api/v1/tickets/{ticket_id}/messages` | Add a customer or agent message |
| `POST` | `/api/v1/tickets/{ticket_id}/triage` | Run and persist triage |
| `GET` | `/api/v1/tickets/{ticket_id}/triage` | Get the latest persisted triage |
| `POST` | `/api/v1/knowledge/documents` | Upload a knowledge document |
| `POST` | `/api/v1/knowledge/search` | Search tenant knowledge |

See [API_CONTRACTS.md](API_CONTRACTS.md) for request and response details.

## Triage confidence

The triage contract keeps three signals separate:

- `model_confidence`: category, intent, priority, sentiment, and overall values
  reported by the model
- `evidence_strength`: backend coverage of category, intent, priority, and
  sentiment grounded in exact ticket excerpts
- `decision_confidence`: backend-derived `low`, `medium`, or `high` signal

Evidence coverage is not a probability. A low decision confidence can be used
as an escalation reason when model confidence or evidence coverage is below
the configured thresholds.

Routine `track_order` requests are normalized to low priority. The text
`ASAP` alone does not force urgent priority; concrete high-impact signals can
still raise priority.

## Evaluations

Knowledge retrieval evaluation:

```powershell
python -m app.evals.knowledge_retrieval_eval
```

Triage evaluation:

```powershell
python -m app.evals.triage_eval
```

Triage evaluation calls the configured LLM provider and can incur usage
charges. Reports are written under `app/evals/`.

## Tests

Run the test suite:

```powershell
python -m pytest
```

Run a focused test file:

```powershell
python -m pytest tests/test_frontend_api.py
```

## Database commands

```powershell
alembic current
alembic history
alembic upgrade head
alembic revision --autogenerate -m "describe the change"
alembic downgrade -1
```

Create and review migrations whenever SQLAlchemy models change.

## Project structure

```text
app/
  api/                 FastAPI routes and dependencies
  core/                Configuration and security
  db/                  SQLAlchemy session and database utilities
  models/              SQLAlchemy models
  repositories/        Data-access implementations
  schemas/             Pydantic request and response models
  services/            Business logic and LLM/embedding adapters
  evals/               Evaluation datasets and reports
streamlit_app.py       Streamlit support workspace entry point
trustdesk_streamlit/   Earlier Streamlit package layout/artifacts
migrations/            Alembic migration scripts
tests/                 pytest suite
.env.example           Example environment configuration
requirements.txt       Python dependencies
alembic.ini            Alembic configuration
```
