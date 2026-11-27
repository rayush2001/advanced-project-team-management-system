
from sqlalchemy.orm import Session

from app.db.models import ActivityLog


def record_activity(
    db: Session,
    *,
    action: str,
    description: str,
    user_id: int | None = None,
    project_id: int | None = None,
    task_id: int | None = None,
) -> ActivityLog:
    """
    Add an activity record to the current database transaction.

    The caller is responsible for committing the transaction.
    """

    activity = ActivityLog(
        action=action,
        description=description,
        user_id=user_id,
        project_id=project_id,
        task_id=task_id,
    )

    db.add(activity)

    return activity
