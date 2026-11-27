from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.db.models.project import Project
from app.db.models.project_member import ProjectMember
from app.db.models.task import Task, TaskStatus
from app.db.models.activity import ActivityLog
from app.db.models.user import User


router = APIRouter(
    prefix="/api/v1/dashboard",
    tags=["Dashboard"],
)


def get_status_value(value: str):
    """
    Find a TaskStatus enum member using its displayed value.
    This avoids depending on the enum member's Python name.
    """
    for status in TaskStatus:
        if status.value == value:
            return status

    raise ValueError(f"Task status '{value}' was not found.")


@router.get("/overview")
def get_dashboard_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return project and task statistics for the current user.

    Admins see all projects.
    Other users see projects they own or belong to.
    """

    # 1. Identify the user's role
    is_admin = (
        current_user.role is not None
        and current_user.role.name == "Admin"
    )

    # 2. Find projects accessible to the user
    if is_admin:
        projects_query = db.query(Project)
    else:
        membership_project_ids = (
            db.query(ProjectMember.project_id)
            .filter(ProjectMember.user_id == current_user.id)
        )

        projects_query = db.query(Project).filter(
            or_(
                Project.owner_id == current_user.id,
                Project.id.in_(membership_project_ids),
            )
        )

    # 3. Get project IDs
    project_ids = [
        project_id
        for (project_id,) in projects_query.with_entities(Project.id).all()
    ]

    total_projects = len(project_ids)

    # 4. Calculate task statistics
    tasks_query = db.query(Task).filter(
        Task.project_id.in_(project_ids)
    )

    total_tasks = tasks_query.count()

    completed_status = get_status_value("Completed")
    in_progress_status = get_status_value("In Progress")
    pending_status = get_status_value("To Do")

    completed_tasks = tasks_query.filter(
        Task.status == completed_status
    ).count()

    in_progress_tasks = tasks_query.filter(
        Task.status == in_progress_status
    ).count()

    pending_tasks = tasks_query.filter(
        Task.status == pending_status
    ).count()

    # 5. Calculate overdue tasks
    overdue_tasks = tasks_query.filter(
        Task.due_date < date.today(),
        Task.status != completed_status,
        Task.due_date.isnot(None),
    ).count()

    # 6. Calculate completion percentage
    completion_rate = (
        round((completed_tasks / total_tasks) * 100, 2)
        if total_tasks > 0
        else 0.0
    )

    # 7. Retrieve recent activities
    activities_query = (
        db.query(ActivityLog, User.full_name)
        .outerjoin(User, ActivityLog.user_id == User.id)
    )

    if not is_admin:
        activities_query = activities_query.filter(
            ActivityLog.project_id.in_(project_ids)
        )

    recent_activities = (
        activities_query
        .order_by(ActivityLog.created_at.desc())
        .limit(10)
        .all()
    )

    activity_data = [
        {
            "id": activity.id,
            "action": activity.action,
            "description": activity.description,
            "user_id": activity.user_id,
            "user_name": user_name,
            "project_id": activity.project_id,
            "task_id": activity.task_id,
            "created_at": activity.created_at,
        }
        for activity, user_name in recent_activities
    ]

    # 8. Return dashboard response
    return {
        "total_projects": total_projects,
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "in_progress_tasks": in_progress_tasks,
        "pending_tasks": pending_tasks,
        "overdue_tasks": overdue_tasks,
        "completion_rate": completion_rate,
        "recent_activities": activity_data,
    }
