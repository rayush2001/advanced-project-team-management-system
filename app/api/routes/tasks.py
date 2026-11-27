
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status
)

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.db.models import (
    Task,
    Project,
    ProjectMember,
    User,
    ActivityLog
)

from app.db.models.task import TaskStatus, TaskPriority

from app.schemas.task import (
    TaskCreate,
    TaskUpdate,
    TaskAssignmentUpdate,
    TaskStatusUpdate,
    TaskRead,
    TaskListResponse
)

from app.services.activity import record_activity

router = APIRouter(
    prefix="/tasks",
    tags=["Task Management"]
)


# --------------------------------------------------
# Helper 1: Retrieve a task or return 404
# --------------------------------------------------

def get_task_or_404(db: Session, task_id: int) -> Task:
    task = db.get(Task, task_id)

    if task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    return task


# --------------------------------------------------
# Helper 2: Retrieve a project or return 404
# --------------------------------------------------

def get_project_or_404(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )

    return project


# --------------------------------------------------
# Helper 3: Check project access
# --------------------------------------------------

def can_view_project(
    db: Session,
    user: User,
    project: Project
) -> bool:

    if user.role.name == "Admin":
        return True

    if project.owner_id == user.id:
        return True

    membership = db.get(
        ProjectMember,
        (project.id, user.id)
    )

    return membership is not None


# --------------------------------------------------
# Helper 4: Check project management permission
# --------------------------------------------------

def can_manage_project(user: User, project: Project) -> bool:
    return (
        user.role.name == "Admin"
        or project.owner_id == user.id
    )


# --------------------------------------------------
# Helper 5: Check whether an assignee belongs to project
# --------------------------------------------------

def get_project_assignee(
    db: Session,
    project_id: int,
    user_id: int
) -> User:

    user = db.get(User, user_id)

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=404,
            detail="Active user not found"
        )

    membership = db.get(
        ProjectMember,
        (project_id, user_id)
    )

    if membership is None:
        raise HTTPException(
            status_code=400,
            detail="The assigned user must be a member of this project"
        )

    return user


# --------------------------------------------------
# Helper 6: Check whether user can access a task
# --------------------------------------------------

def check_task_access(
    db: Session,
    current_user: User,
    task: Task
):
    project = get_project_or_404(db, task.project_id)

    if not can_view_project(db, current_user, project):
        raise HTTPException(
            status_code=403,
            detail="You do not have access to this task"
        )

    return project


# --------------------------------------------------
# 1. Create a task
# --------------------------------------------------

@router.post(
    "/",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED
)
def create_task(
    task_data: TaskCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    project = get_project_or_404(db, task_data.project_id)

    if not can_manage_project(current_user, project):
        raise HTTPException(
            status_code=403,
            detail="Only the Admin or project owner can create tasks"
        )

    # Validate the assigned user, if supplied.
    if task_data.assigned_to is not None:
        get_project_assignee(
            db,
            project.id,
            task_data.assigned_to
        )

    new_task = Task(
        title=task_data.title,
        description=task_data.description,
        priority=task_data.priority,
        due_date=task_data.due_date,
        project_id=project.id,
        assigned_to=task_data.assigned_to,
        created_by=current_user.id
    )

    try:
        db.add(new_task)

        record_activity(
        db,
        action="Task Created",
        description=f"Created task: {new_task.title}",
        user_id=current_user.id,
        project_id=project.id,
        task_id=new_task.id,
        )
        db.commit()
        db.refresh(new_task)

    except Exception:
        db.rollback()
        raise

    return new_task


# --------------------------------------------------
# 2. List tasks with pagination and filters
# --------------------------------------------------

@router.get("/", response_model=TaskListResponse)
def list_tasks(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],

    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),

    project_id: int | None = Query(default=None, gt=0),
    assigned_to: int | None = Query(default=None, gt=0),

    task_status: TaskStatus | None = Query(default=None, alias="status"),
    priority: TaskPriority | None = Query(default=None),

    search: str | None = Query(default=None)
):
    filters = []

    # Non-admin users can only view tasks from projects
    # they own or belong to.
    if current_user.role.name != "Admin":
        filters.append(
            Task.project.has(
                or_(
                    Project.owner_id == current_user.id,
                    Project.members.any(
                        ProjectMember.user_id == current_user.id
                    )
                )
            )
        )

    if project_id is not None:
        filters.append(Task.project_id == project_id)

    if assigned_to is not None:
        filters.append(Task.assigned_to == assigned_to)

    if task_status is not None:
        filters.append(Task.status == task_status)

    if priority is not None:
        filters.append(Task.priority == priority)

    if search:
        search_term = f"%{search.strip()}%"
        filters.append(
            or_(
                Task.title.ilike(search_term),
                Task.description.ilike(search_term)
            )
        )

    total = db.scalar(
        select(func.count(Task.id)).where(*filters)
    ) or 0

    tasks = db.scalars(
        select(Task)
        .where(*filters)
        .order_by(Task.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": tasks,
        "total": total,
        "page": page,
        "page_size": page_size
    }


# --------------------------------------------------
# 3. Get individual task details
# --------------------------------------------------

@router.get("/{task_id}", response_model=TaskRead)
def get_task(
    task_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    task = get_task_or_404(db, task_id)

    check_task_access(db, current_user, task)

    return task


# --------------------------------------------------
# 4. Update task details
# --------------------------------------------------

@router.put("/{task_id}", response_model=TaskRead)
def update_task(
    task_id: int,
    task_data: TaskUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    task = get_task_or_404(db, task_id)

    project = check_task_access(db, current_user, task)

    # Admin, project owner, or task creator can edit details.
    can_edit = (
        current_user.role.name == "Admin"
        or project.owner_id == current_user.id
        or task.created_by == current_user.id
    )

    if not can_edit:
        raise HTTPException(
            status_code=403,
            detail="You cannot edit this task"
        )

    update_data = task_data.model_dump(exclude_unset=True)

    if "title" in update_data:
        if update_data["title"] is None:
            raise HTTPException(
                status_code=422,
                detail="Task title cannot be null"
            )

    if "priority" in update_data:
        if update_data["priority"] is None:
            raise HTTPException(
                status_code=422,
                detail="Task priority cannot be null"
            )

    for field, value in update_data.items():
        setattr(task, field, value)

    record_activity(
    db,
    action="Task Updated",
    description=f"Updated task: {task.title}",
    user_id=current_user.id,
    project_id=project.id,
    task_id=task.id,
    )
    db.commit()
    db.refresh(task)

    return task


# --------------------------------------------------
# 5. Assign or reassign a task
# --------------------------------------------------

@router.patch(
    "/{task_id}/assignment",
    response_model=TaskRead
)
def assign_task(
    task_id: int,
    assignment_data: TaskAssignmentUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    task = get_task_or_404(db, task_id)

    project = check_task_access(db, current_user, task)

    if not can_manage_project(current_user, project):
        raise HTTPException(
            status_code=403,
            detail="Only the Admin or project owner can assign tasks"
        )

    if assignment_data.assigned_to is not None:
        get_project_assignee(
            db,
            project.id,
            assignment_data.assigned_to
        )

    # None means unassign the task.
    task.assigned_to = assignment_data.assigned_to

    db.commit()
    db.refresh(task)

    return task


# --------------------------------------------------
# 6. Update task status
# --------------------------------------------------

@router.patch(
    "/{task_id}/status",
    response_model=TaskRead
)
def update_task_status(
    task_id: int,
    status_data: TaskStatusUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    task = get_task_or_404(db, task_id)

    project = check_task_access(db, current_user, task)

    can_update_status = (
        current_user.role.name == "Admin"
        or project.owner_id == current_user.id
        or task.assigned_to == current_user.id
    )

    if not can_update_status:
        raise HTTPException(
            status_code=403,
            detail="Only the Admin, project owner, or assigned user can update task status"
        )

    old_status = task.status
    task.status = status_data.status

    record_activity(
    db,
    action="Task Status Changed",
    description=(
        f"Changed task '{task.title}' status "
        f"from {old_status.value} "
        f"to {task.status.value}"
    ),
    user_id=current_user.id,
    project_id=project.id,
    task_id=task.id,
    )
    db.commit()
    db.refresh(task)

    return task


# --------------------------------------------------
# 7. Delete a task
# --------------------------------------------------

@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    task = get_task_or_404(db, task_id)

    project = check_task_access(db, current_user, task)

    if not can_manage_project(current_user, project):
        raise HTTPException(
            status_code=403,
            detail="Only the Admin or project owner can delete tasks"
        )

    try:
        # Preserve activity records while removing their task reference.
        db.query(ActivityLog).filter(
            ActivityLog.task_id == task.id
        ).update(
            {ActivityLog.task_id: None},
            synchronize_session=False
        )

        record_activity(
        db,
        action="Task Deleted",
        description=f"Deleted task: {task.title} (ID: {task.id})",
        user_id=current_user.id,
        project_id=project.id,
        task_id=None,
        )
        db.delete(task)
        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "message": "Task deleted successfully",
        "task_id": task_id
    }
