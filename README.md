# TrustDesk

TrustDesk is an AI support operations backend built with FastAPI, SQLAlchemy, Alembic, and PostgreSQL. It provides the foundation for tenant-aware customer support operations, including customers, orders, and support tickets.

## Implemented Features

- FastAPI application with an API versioned ticket route
- Health check endpoint
- PostgreSQL database configuration through environment variables
- SQLAlchemy models for:
  - Tenants
  - Customers
  - Orders
  - Tickets
- Tenant-aware relationships and composite foreign-key constraints
- Alembic migrations for tenants, customers, orders, and tickets
- Database connection validation utility
- Tenant-scoped customer creation, listing, detail, and updates
- Tenant-scoped order creation, listing, and detail
- Tenant-scoped ticket creation, filtering, detail, and updates
- Ticket activity history and customer/agent messages

## Prerequisites

- Python 3.10 or newer
- PostgreSQL
- Windows PowerShell

## Setup and Installation

1. Open PowerShell in the project directory:

   ```powershell
   cd G:\Airtribe\Projects\TrustDesk
   ```

2. Create and activate a virtual environment:

   ```powershell
   py -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks the activation script, run:

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\venv\Scripts\Activate.ps1
   ```

3. Install the dependencies:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. Create the local PostgreSQL database and user. Run this in `psql` as a PostgreSQL administrator:

   ```sql
   CREATE USER trustdesk_user WITH PASSWORD 'change_this_password';
   CREATE DATABASE trustdesk OWNER trustdesk_user;
   ```

5. Create the application environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

   Update `.env` with credentials for your PostgreSQL instance:

   ```dotenv
   DATABASE_URL=postgresql+psycopg://trustdesk_user:change_this_password@localhost:5432/trustdesk
   ```

6. Apply the database migrations:

   ```powershell
   alembic upgrade head
   ```

   The knowledge embedding migration requires PostgreSQL's `pgvector`
   extension to be installed on the database server. For PostgreSQL 17 on
   Windows, install or build the matching `vector` extension and confirm
   `CREATE EXTENSION vector;` succeeds before applying the migration.

7. Verify the database connection:

   ```powershell
   python app\db\check_connection.py
   ```

   A successful connection prints `Database connection successful: 1`.

## Run the Application

Start the FastAPI development server:

```powershell
uvicorn app.main:app --reload
```

The API will be available at:

- Application: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

## Support agent frontend

With the backend running, start the Streamlit support workspace in a second
PowerShell window:

```powershell
streamlit run streamlit_app.py
```

The UI opens at http://localhost:8501. Sign in with an existing TrustDesk
account or create a workspace account. The default API address is
`http://127.0.0.1:8000`; set `TRUSTDESK_API_URL` or change it in the sidebar
when the backend is hosted elsewhere.

The workspace provides overview, ticket, customer, order, knowledge, triage,
response-draft, and escalation views. The Streamlit UI uses the shared
`app.frontend_api.APIClient` to call the documented FastAPI endpoints. Draft
approval records the reviewed text but does not send a customer message.
Escalation visibility is based on saved triage results; the API does not
provide a dedicated escalation assignment or resolution workflow.

## API Endpoints

The complete payload, path variable, query parameter, response, and example
reference is maintained in [API_CONTRACTS.md](API_CONTRACTS.md).

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Returns service health information |
| `POST` | `/api/v1/customers` | Creates a customer |
| `GET` | `/api/v1/customers` | Lists customers; accepts `limit` and `offset` |
| `GET` | `/api/v1/customers/{customer_id}` | Gets customer details |
| `PATCH` | `/api/v1/customers/{customer_id}` | Updates a customer's name or email |
| `POST` | `/api/v1/orders` | Creates an order for a customer |
| `GET` | `/api/v1/orders` | Lists orders; accepts `status`, `customer_id`, `limit`, and `offset` |
| `GET` | `/api/v1/orders/{order_id}` | Gets order details |
| `POST` | `/api/v1/tickets` | Creates a support ticket |
| `GET` | `/api/v1/tickets` | Lists tickets; accepts `status`, `customer_id`, `order_id`, `channel`, `limit`, and `offset` |
| `GET` | `/api/v1/tickets/{ticket_id}` | Gets ticket details |
| `PATCH` | `/api/v1/tickets/{ticket_id}` | Updates ticket fields and records activity |
| `GET` | `/api/v1/tickets/{ticket_id}/history` | Retrieves ticket activity, including messages |
| `POST` | `/api/v1/tickets/{ticket_id}/messages` | Adds a customer or agent message |
| `POST` | `/api/v1/tickets/{ticket_id}/triage` | Runs synchronous AI ticket triage and persists the latest result |
| `GET` | `/api/v1/tickets/{ticket_id}/triage` | Retrieves the latest triage result |

Triage responses keep three signals separate:

- `model_confidence` contains the confidence values reported by the model.
- `evidence_strength` reports the fraction of category, intent, priority, and
  sentiment fields supported by exact excerpts from the ticket. It is coverage,
  not a probability.
- `decision_confidence` is a backend-derived `low`, `medium`, or `high` level
  based on overall/category/intent/priority model confidence and evidence
  coverage. `low` is used when a model confidence falls below its configured
  floor or evidence coverage is below its minimum; `high` requires all four
  evidence fields and confidence at or above its configured high threshold.
  Escalation reasons, including low decision confidence, are returned
  separately from these signals.
- Routine `track_order` requests are normalized to low priority; "ASAP" alone
  does not trigger an urgent override. Concrete high-impact signals still can.

Example requests:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/health
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/v1/tickets
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/tickets `
  -ContentType "application/json" `
  -Body '{"customer_id":"00000000-0000-0000-0000-000000000002","channel":"email","subject":"Damaged item","body":"The item arrived damaged."}'
```

## Ticket Triage Evaluation

The ecommerce triage dataset covers order tracking, return requests, refund
status, fit issues, and damaged items, along with existing safety and
ambiguity cases. Run the model evaluation with:

```powershell
python -m app.evals.triage_eval
```

This sends the synthetic evaluation examples to the configured LLM provider
and may incur usage charges. The resulting per-case report is written to
`app/evals/triage_evaluation_report.json`.

## Database Commands

Check migration status:

```powershell
alembic current
```

View pending migration history:

```powershell
alembic history
```

Create a new migration after changing SQLAlchemy models:

```powershell
alembic revision --autogenerate -m "describe the change"
alembic upgrade head
```

Roll back the latest migration:

```powershell
alembic downgrade -1
```

## Project Structure

```text
app/
  api/routes/       FastAPI route definitions
  core/             Application configuration
  db/               SQLAlchemy engine and database utilities
  models/           SQLAlchemy database models
  repositories/     Data access implementations
  schemas/          Pydantic API response models
  services/         Application and ticket services
migrations/         Alembic migration scripts
.env.example        Example database configuration
requirements.txt    Python dependencies
```
