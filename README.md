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
- In-memory ticket repository with a sample ticket response
- Pydantic response schema for ticket data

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

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Returns service health information |
| `GET` | `/api/v1/tickets` | Lists support tickets |

Example requests:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/health
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/v1/tickets
```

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
