# MedLink - Smart Hospital Operations and Emergency Management Platform

MedLink is a hospital management platform designed to simplify hospital operations, improve coordination between healthcare staff, and manage patient-related workflows through a centralized system.

The project is developed using **Python, FastAPI, PostgreSQL, and SQLAlchemy** with role-based access control and hospital-level data isolation.

## Key Features

- Role-based authentication and authorization.
- Multi-hospital data isolation.
- Patient and doctor management.
- Appointment management.
- Medical records management.
- Hospital departments and room management.
- Bed management and hospital navigation.
- Patient queue management.
- Medicine inventory management.
- Medicine stock IN/OUT transactions.
- Medicine reorder requests and receipts.
- Low-stock notifications.
- Notification read status and unread count.
- Automated database migrations.
- API testing using Pytest.

## User Roles

MedLink supports the following roles:

| Role ID | User Role |
|---|---|
| 1 | Super Admin |
| 2 | Hospital Admin |
| 3 | Doctor |
| 4 | Nurse |
| 5 | Receptionist |
| 6 | Lab Staff |
| 7 | Pharmacist |
| 8 | Patient |

Hospital-level users are restricted to accessing data belonging to their respective hospitals.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Backend programming |
| FastAPI | REST API framework |
| PostgreSQL | Relational database |
| SQLAlchemy | ORM and database operations |
| AsyncPG | Asynchronous PostgreSQL driver |
| Alembic | Database migrations |
| Pydantic | Data validation |
| Celery | Background task processing |
| Redis | Message broker / supporting services |
| Pytest | Automated testing |
| HTTPX | API testing |
| Ruff | Code linting and formatting |
| Mypy | Static type checking |

## Project Structure

```text
MedLink/
â”‚
â”œâ”€â”€ alembic/
â”‚   â””â”€â”€ versions/          # Database migration files
â”‚
â”œâ”€â”€ app/
â”‚   â”œâ”€â”€ core/              # Core configuration and database
â”‚   â”œâ”€â”€ job/               # Background jobs
â”‚   â”œâ”€â”€ models/            # SQLAlchemy models
â”‚   â”œâ”€â”€ router/            # API endpoints
â”‚   â””â”€â”€ schema/            # Pydantic schemas
â”‚
â”œâ”€â”€ tests/                 # Automated tests
â”‚
â”œâ”€â”€ .env.sample            # Environment variable template
â”œâ”€â”€ .gitignore
â”œâ”€â”€ alembic.ini
â”œâ”€â”€ Dockerfile
â”œâ”€â”€ docker-compose.yml
â”œâ”€â”€ pyproject.toml
â”œâ”€â”€ requirements.txt
â””â”€â”€ README.md
```

## Prerequisites

Install the following before running the project:

- Python 3.12
- PostgreSQL
- Redis (for background services)
- Git

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/SdVahida27/media-link-smart-Hospital-operations-and-emergency-management-platform-development-process.git
```

### 2. Open the Project Folder

```bash
cd media-link-smart-Hospital-operations-and-emergency-management-platform-development-process
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 4. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 5. Configure Environment Variables

Create a local `.env` file using the provided template:

```powershell
Copy-Item .env.sample .env
```

Configure the required database and application settings in `.env`.

Do not commit `.env` or expose database passwords, secret keys, or other credentials.

### 6. Run Database Migrations

After configuring the database connection:

```bash
alembic upgrade head
```

### 7. Start the FastAPI Application

```bash
uvicorn app.main:app --reload --port 8001
```

The API will be available at:

```text
http://127.0.0.1:8001
```

## API Documentation

FastAPI provides interactive API documentation through Swagger UI.

Open:

```text
http://127.0.0.1:8001/api/docs
```

Use Swagger UI to explore endpoints and test API requests.

## Testing

The project uses Pytest and HTTPX for automated testing.

For the test environment, configure `.env.test` with a separate test database. Do not use the production or development database for tests.

On Windows PowerShell:

```powershell
$env:ENV_MODE = "test"
python -m pytest -q
```

## Database Management

Alembic is used to manage database schema changes.

Check the current migration:

```bash
alembic current
```

View migration history:

```bash
alembic history
```

Upgrade the database:

```bash
alembic upgrade head
```

## Future Enhancements

- AI-based emergency severity prediction.
- Hospital bed occupancy prediction.
- Improved emergency resource coordination.
- Additional analytics and reporting features.
- Expanded multi-tenant hospital services.

## License

This project includes an MIT License. Refer to the [LICENSE](LICENSE) file for details.

