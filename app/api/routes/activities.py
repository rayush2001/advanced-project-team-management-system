
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.db.models import (
    ActivityLog,
    Project,
    ProjectMember,
    Task,
    User,
)
from app.schemas.activity import (
    ActivityRead,
    ActivityListResponse,
)


router = APIRouter(tags=["Activity Logs"])


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def is_admin(user: User) -> bool:
    return user.role.name == "Admin"


def get_project_or_404(db: Session, project_id: int):
    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    return project


def get_task_or_404(db: Session, task_id: int):
    task = db.get(Task, task_id)

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    return task


def check_project_access(
    db: Session,
    user: User,
    project: Project,
):
    if is_admin(user):
        return

    if project.owner_id == user.id:
        return

    membership = db.get(
        ProjectMember,
        (project.id, user.id),
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this project",
        )


# --------------------------------------------------
# SHARED PAGINATION
# --------------------------------------------------

def get_activity_response(
    db: Session,
    query,
    page: int,
    page_size: int,
):
    total = db.scalar(
        select(func.count()).select_from(
            query.order_by(None).subquery()
        )
    ) or 0

    activities = db.scalars(
        query
        .order_by(
            ActivityLog.created_at.desc(),
            ActivityLog.id.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": activities,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


# --------------------------------------------------
# GET ACCESSIBLE ACTIVITIES
# GET /api/v1/activities
# --------------------------------------------------

@router.get(
    "/api/v1/activities",
    response_model=ActivityListResponse,
)
def list_activities(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    project_id: int | None = Query(default=None, gt=0),
    task_id: int | None = Query(default=None, gt=0),
    action: str | None = Query(default=None, min_length=1),
):
    query = select(ActivityLog)

    # Admin can view all activity records.
    if not is_admin(current_user):

        accessible_projects = select(Project.id).where(
            or_(
                Project.owner_id == current_user.id,
                Project.members.any(
                    ProjectMember.user_id == current_user.id
                ),
            )
        )

        query = query.where(
            ActivityLog.project_id.in_(accessible_projects)
        )

    # Optional project filter.
    if project_id is not None:
        project = get_project_or_404(db, project_id)
        check_project_access(db, current_user, project)

        query = query.where(
            ActivityLog.project_id == project_id
        )

    # Optional task filter.
    if task_id is not None:
        task = get_task_or_404(db, task_id)
        project = get_project_or_404(db, task.project_id)
        check_project_access(db, current_user, project)

        query = query.where(
            ActivityLog.task_id == task_id
        )

    # Optional action filter.
    if action is not None:
        query = query.where(
            ActivityLog.action.ilike(f"%{action.strip()}%")
        )

    return get_activity_response(
        db,
        query,
        page,
        page_size,
    )


# --------------------------------------------------
# GET PROJECT ACTIVITIES
# GET /api/v1/projects/{project_id}/activities
# --------------------------------------------------

@router.get(
    "/api/v1/projects/{project_id}/activities",
    response_model=ActivityListResponse,
)
def list_project_activities(
    project_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):

    project = get_project_or_404(db, project_id)

    check_project_access(db, current_user, project)

    query = select(ActivityLog).where(
        ActivityLog.project_id == project_id
    )

    return get_activity_response(
        db,
        query,
        page,
        page_size,
    )


# --------------------------------------------------
# GET TASK ACTIVITIES
# GET /api/v1/tasks/{task_id}/activities
# --------------------------------------------------

@router.get(
    "/api/v1/tasks/{task_id}/activities",
    response_model=ActivityListResponse,
)
def list_task_activities(
    task_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):

    task = get_task_or_404(db, task_id)

    project = get_project_or_404(db, task.project_id)

    check_project_access(db, current_user, project)

    query = select(ActivityLog).where(
        ActivityLog.task_id == task_id
    )

    return get_activity_response(
        db,
        query,
        page,
        page_size,
    )
