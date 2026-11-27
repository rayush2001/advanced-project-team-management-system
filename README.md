# Advanced Project & Team Management System

A backend application developed using Python and FastAPI to help administrators and project managers manage projects, team members, tasks, assignments, deadlines, and project progress.

## 1. Project Overview

The Advanced Project & Team Management System provides APIs for managing projects and tasks, controlling user access, collaborating through task comments, tracking activities, and viewing dashboard statistics.

## 2. Technology Stack

- **Language:** Python
- **Backend Framework:** FastAPI
- **Database:** PostgreSQL
- **ORM:** SQLAlchemy
- **Database Migrations:** Alembic
- **Authentication:** JWT
- **Password Hashing:** Argon2
- **API Documentation:** Swagger UI / OpenAPI
- **Testing:** Pytest

## 3. Main Features

- User registration and login
- JWT-based authentication
- Role-based access control
- User management
- Project creation, updating, viewing, and deletion
- Project member management
- Task creation and management
- Task assignment and status updates
- Task priorities and due dates
- Task comments
- Activity logs and audit trail
- Dashboard statistics
- Pagination, filtering, and input validation

## 4. User Roles

The system supports three roles:

- **Admin:** Administrative access to users, projects, and system information.
- **Project Manager:** Project management and team coordination permissions.
- **Team Member:** Access to assigned or accessible projects and tasks, subject to permissions.

Actual permissions are enforced by the backend APIs.

## 5. Project Structure

```text
backend/
├── app/
│   ├── core/
│   ├── db/
│   │   └── models/
│   ├── api/
│   │   └── routes/
│   ├── schemas/
│   ├── services/
│   └── main.py
├── tests/
│   ├── unit/
│   ├── integration/
│   └── conftest.py
├── alembic/
├── alembic.ini
├── .env.example
├── .gitignore
├── pytest.ini
├── requirements.txt
└── README.md
```

## 6. Installation

### Prerequisites

- Python 3.12
- PostgreSQL
- Git

### Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd advanced-project-team-management-system/backend
```

### Create a virtual environment

```powershell
python -m venv .venv
```

### Install dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 7. Environment Configuration

Create a `.env` file in the backend directory using `.env.example` as a reference.

Configure the following values:

```env
APP_NAME=Advanced Project and Team Management System
DEBUG=False

DB_HOST=localhost
DB_PORT=5432
DB_NAME=project_management_db
DB_USER=your_database_username
DB_PASSWORD=your_database_password

SECRET_KEY=replace_with_a_secure_random_secret
ACCESS_TOKEN_EXPIRE_MINUTES=30

ALLOWED_ORIGINS=http://localhost:3000
```

Use your actual configuration variable names and values. Never commit your real `.env` file or database credentials to GitHub.

## 8. Database Setup

Create the PostgreSQL database:

```sql
CREATE DATABASE project_management_db;
```

Run database migrations:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Seed the predefined roles if required:

```powershell
.\.venv\Scripts\python.exe -m app.db.seed
```

Create the initial administrator using the project's administrator creation script:

```powershell
.\.venv\Scripts\python.exe -m app.db.create_admin
```

## 9. Run the Application

From the backend directory:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Application URL:

http://127.0.0.1:8000

Swagger API documentation:

http://127.0.0.1:8000/docs

OpenAPI schema:

http://127.0.0.1:8000/openapi.json

## 10. Main API Groups

| API group | Base path |
|---|---|
| Authentication | `/api/v1/auth` |
| Users | `/api/v1/users` |
| Projects | `/api/v1/projects` |
| Tasks | `/api/v1/tasks` |
| Comments | `/api/v1/comments` and task comment routes |
| Activities | `/api/v1/activities` |
| Dashboard | `/api/v1/dashboard` |

Refer to Swagger UI for the complete list of routes, parameters, request bodies, and responses.

## 11. Testing

Run the automated tests:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## 12. Database Tables

The database contains the following main tables:

1. roles
2. users
3. projects
4. project_members
5. tasks
6. task_comments
7. activity_logs

## 13. Security

- Passwords are stored as hashes.
- JWT tokens are used for authentication.
- Role-based authorization protects restricted operations.
- Environment variables hold sensitive configuration.
- API inputs are validated using Pydantic schemas.

## 14. API Documentation

Interactive API documentation is available through FastAPI Swagger UI at `/docs`.

## 15. Project Status

Developed as a backend project using FastAPI and PostgreSQL.

