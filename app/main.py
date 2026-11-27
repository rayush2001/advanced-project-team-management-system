from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from sqlalchemy import text

from app.core.config import settings
from app.db.session import engine

from app.api.routes import (
    auth,
    users,
    projects,
    tasks,
    comments,
    activities
)

from app.api.routes import dashboard

app = FastAPI(
    title=settings.APP_NAME,
    description="Backend API for managing projects, teams, tasks and activities.",
    version="1.0.0"
)


# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# Register API routers
app.include_router(auth.router,prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(projects.router, prefix="/api/v1")
app.include_router(tasks.router, prefix="/api/v1")

app.include_router(comments.router)
app.include_router(activities.router)
app.include_router(dashboard.router)

@app.get("/")
def home():

    return {
        "message": "Welcome to Project & Team Management API",
        "status": "Running"
    }


@app.get("/health")
def health_check():

    return {
        "status": "healthy",
        "service": "Project Management Backend"
    }


@app.get("/health/database")
def database_health():

    try:

        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "database": "Connected",
            "status": "healthy"
        }

    except Exception:

        return {
            "database": "Disconnected",
            "status": "unhealthy"
        }