
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.db.models import (
    Task,
    TaskComment,
    Project,
    ProjectMember,
    User,
)
from app.schemas.comment import (
    CommentCreate,
    CommentUpdate,
    CommentRead,
    CommentListResponse,
)

from app.services.activity import record_activity


router = APIRouter(tags=["Task Comments"])


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def get_task_or_404(db: Session, task_id: int):
    task = db.get(Task, task_id)

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    return task


def get_comment_or_404(db: Session, comment_id: int):
    comment = db.get(TaskComment, comment_id)

    if comment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comment not found",
        )

    return comment


def get_project_or_404(db: Session, project_id: int):
    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    return project


def is_admin(user: User) -> bool:
    return user.role.name == "Admin"


def can_view_project(
    db: Session,
    user: User,
    project: Project,
) -> bool:

    if is_admin(user):
        return True

    if project.owner_id == user.id:
        return True

    membership = db.get(
        ProjectMember,
        (project.id, user.id),
    )

    return membership is not None


def check_task_access(
    db: Session,
    user: User,
    task: Task,
):
    project = get_project_or_404(db, task.project_id)

    if not can_view_project(db, user, project):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this task",
        )

    return project


# --------------------------------------------------
# CREATE COMMENT
# POST /api/v1/tasks/{task_id}/comments
# --------------------------------------------------

@router.post(
    "/api/v1/tasks/{task_id}/comments",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_comment(
    task_id: int,
    comment_data: CommentCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):

    task = get_task_or_404(db, task_id)

    check_task_access(db, current_user, task)

    new_comment = TaskComment(
        content=comment_data.content,
        task_id=task.id,
        user_id=current_user.id,
    )

    db.add(new_comment)

    record_activity(
    db,
    action="Comment Created",
    description=f"Added a comment to task: {task.title}",
    user_id=current_user.id,
    project_id=task.project_id,
    task_id=task.id,
    )
    db.commit()
    db.refresh(new_comment)

    return new_comment


# --------------------------------------------------
# LIST COMMENTS
# GET /api/v1/tasks/{task_id}/comments
# --------------------------------------------------

@router.get(
    "/api/v1/tasks/{task_id}/comments",
    response_model=CommentListResponse,
)
def list_task_comments(
    task_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):

    task = get_task_or_404(db, task_id)

    check_task_access(db, current_user, task)

    base_query = select(TaskComment).where(
        TaskComment.task_id == task_id
    )

    total = db.scalar(
        select(func.count()).select_from(
            base_query.subquery()
        )
    )

    comments = db.scalars(
        base_query
        .order_by(TaskComment.created_at.asc(), TaskComment.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": comments,
        "total": total or 0,
        "page": page,
        "page_size": page_size,
    }


# --------------------------------------------------
# UPDATE COMMENT
# PUT /api/v1/comments/{comment_id}
# --------------------------------------------------

@router.put(
    "/api/v1/comments/{comment_id}",
    response_model=CommentRead,
)
def update_comment(
    comment_id: int,
    comment_data: CommentUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):

    comment = get_comment_or_404(db, comment_id)

    task = get_task_or_404(db, comment.task_id)

    check_task_access(db, current_user, task)

    if (
        comment.user_id != current_user.id
        and not is_admin(current_user)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only edit your own comments",
        )

    comment.content = comment_data.content

    record_activity(
    db,
    action="Comment Updated",
    description=f"Updated a comment on task: {task.title}",
    user_id=current_user.id,
    project_id=task.project_id,
    task_id=task.id,
    )
    db.commit()
    db.refresh(comment)

    return comment


# --------------------------------------------------
# DELETE COMMENT
# DELETE /api/v1/comments/{comment_id}
# --------------------------------------------------

@router.delete(
    "/api/v1/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_comment(
    comment_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):

    comment = get_comment_or_404(db, comment_id)

    task = get_task_or_404(db, comment.task_id)

    project = check_task_access(db, current_user, task)

    is_author = comment.user_id == current_user.id
    is_project_owner = project.owner_id == current_user.id

    if not (
        is_author
        or is_admin(current_user)
        or is_project_owner
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this comment",
        )

    record_activity(
    db,
    action="Comment Deleted",
    description=f"Deleted a comment from task: {task.title}",
    user_id=current_user.id,
    project_id=task.project_id,
    task_id=task.id,
    )
    db.delete(comment)
    db.commit()

    return None
