from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status
)

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.db.session import get_db
from app.db.models import Project, ProjectMember, User
from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectRead,
    ProjectListResponse,
    ProjectMemberCreate,
    ProjectMemberRead
)

from app.services.activity import record_activity
from app import db


router = APIRouter(
    prefix="/projects",
    tags=["Project Management"]
)


# Helper 1: Check whether user can manage a project
def can_manage_project(user: User, project: Project) -> bool:
    return (
        user.role.name == "Admin"
        or project.owner_id == user.id
    )

# Helper 2: Check whether user can view a project
def can_view_project(user: User, project: Project) -> bool:
    if user.role.name == "Admin":
        return True

    if project.owner_id == user.id:
        return True

    return any(
        member.user_id == user.id
        for member in project.members
    )


# Helper 3: Get a project or return 404
def get_project_or_404(
    db: Session,
    project_id: int
) -> Project:

    project = db.scalar(
        select(Project)
        .options(joinedload(Project.owner))
        .where(Project.id == project_id)
    )

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )

    return project


# 1. Create a project
@router.post(
    "/",
    response_model=ProjectRead,
    status_code=status.HTTP_201_CREATED
)
def create_project(
    project_data: ProjectCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    if current_user.role.name not in ["Admin", "Project Manager"]:
        raise HTTPException(
            status_code=403,
            detail="Only Admins and Project Managers can create projects"
        )

    new_project = Project(
        name=project_data.name.strip(),
        description=project_data.description,
        start_date=project_data.start_date,
        end_date=project_data.end_date,
        owner_id=current_user.id
    )

    try:
        db.add(new_project)
        db.flush()

        # Automatically add the creator as a project member.
        owner_membership = ProjectMember(
            project_id=new_project.id,
            user_id=current_user.id,
            added_by=current_user.id
        )


        db.add(owner_membership)

        # Record project creation activity
        record_activity(
        db,
        action="Project Created",
        description=f"Created project: {new_project.name}",
        user_id=current_user.id,
        project_id=new_project.id
        )
        db.commit()
        db.refresh(new_project)

    except Exception:
        db.rollback()
        raise

    return new_project


# 2. List accessible projects with pagination
@router.get("/", response_model=ProjectListResponse)
def list_projects(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    search: str | None = Query(default=None)
):
    filters = []

    # Admins can see all projects.
    # Other users see only projects they own or belong to.
    if current_user.role.name != "Admin":
        filters.append(
            or_(
                Project.owner_id == current_user.id,
                Project.members.any(
                    ProjectMember.user_id == current_user.id
                )
            )
        )

    if search:
        search_term = f"%{search.strip()}%"
        filters.append(
            or_(
                Project.name.ilike(search_term),
                Project.description.ilike(search_term)
            )
        )

    total = db.scalar(
        select(func.count(Project.id)).where(*filters)
    ) or 0

    projects = db.scalars(
        select(Project)
        .where(*filters)
        .order_by(Project.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": projects,
        "total": total,
        "page": page,
        "page_size": page_size
    }


# 3. Get individual project details
@router.get("/{project_id}", response_model=ProjectRead)
def get_project(
    project_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    project = get_project_or_404(db, project_id)

    if not can_view_project(current_user, project):
        raise HTTPException(
            status_code=403,
            detail="You do not have access to this project"
        )

    return project


# 4. Update a project
@router.put("/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: int,
    project_data: ProjectUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    project = get_project_or_404(db, project_id)

    if not can_manage_project(current_user, project):
        raise HTTPException(
            status_code=403,
            detail="You cannot update this project"
        )

    update_data = project_data.model_dump(exclude_unset=True)

    if "name" in update_data:
        if update_data["name"] is None:
            raise HTTPException(
                status_code=422,
                detail="Project name cannot be null"
            )

        update_data["name"] = update_data["name"].strip()

        if len(update_data["name"]) < 2:
            raise HTTPException(
                status_code=422,
                detail="Project name must contain at least 2 characters"
            )

    new_start_date = update_data.get(
        "start_date",
        project.start_date
    )

    new_end_date = update_data.get(
        "end_date",
        project.end_date
    )

    if (
        new_start_date is not None
        and new_end_date is not None
        and new_end_date < new_start_date
    ):
        raise HTTPException(
            status_code=422,
            detail="End date cannot be before start date"
        )

    for field, value in update_data.items():
        setattr(project, field, value)

    record_activity(
    db,
    action="Project Updated",
    description=f"Updated project: {project.name}",
    user_id=current_user.id,
    project_id=project.id,
    )   

    db.commit()
    db.refresh(project)

    return project


# 5. Delete a project
@router.delete("/{project_id}")
def delete_project(
    project_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    project = get_project_or_404(db, project_id)

    if not can_manage_project(current_user, project):
        raise HTTPException(
            status_code=403,
            detail="You cannot delete this project"
        )

    record_activity(
    db,
    action="Project Deleted",
    description=f"Deleted project: {project.name} (ID: {project.id})",
    user_id=current_user.id,
    project_id=None,
    )
    
    db.delete(project)
    db.commit()

    return {
        "message": "Project deleted successfully",
        "project_id": project_id
    }



# 6. Add a team member to a project
@router.post(
    "/{project_id}/members",
    response_model=ProjectMemberRead,
    status_code=status.HTTP_201_CREATED
)
def add_project_member(
    project_id: int,
    member_data: ProjectMemberCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    project = get_project_or_404(db, project_id)

    if not can_manage_project(current_user, project):
        raise HTTPException(
            status_code=403,
            detail="You cannot manage this project's members"
        )

    new_member = db.scalar(
        select(User)
        .options(joinedload(User.role))
        .where(
            User.id == member_data.user_id,
            User.is_active.is_(True)
        )
    )

    if new_member is None:
        raise HTTPException(
            status_code=404,
            detail="Active user not found"
        )

    existing_membership = db.get(
        ProjectMember,
        (project_id, member_data.user_id)
    )

    if existing_membership is not None:
        raise HTTPException(
            status_code=409,
            detail="User is already a member of this project"
        )

    membership = ProjectMember(
        project_id=project_id,
        user_id=new_member.id,
        added_by=current_user.id
    )

    db.add(membership)

    record_activity(
    db,
    action="Member Added",
    description=f"Added user ID {new_member.id} to project: {project.name}",
    user_id=current_user.id,
    project_id=project.id,
    )
    db.commit()
    db.refresh(membership)

    return {
        "user": new_member,
        "added_at": membership.added_at,
        "added_by": membership.added_by
    }



# 7. List project members
@router.get(
    "/{project_id}/members",
    response_model=list[ProjectMemberRead]
)
def list_project_members(
    project_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    project = get_project_or_404(db, project_id)

    if not can_view_project(current_user, project):
        raise HTTPException(
            status_code=403,
            detail="You cannot view this project's members"
        )

    memberships = db.scalars(
        select(ProjectMember)
        .options(
            joinedload(ProjectMember.user).joinedload(User.role)
        )
        .where(ProjectMember.project_id == project_id)
        .order_by(ProjectMember.added_at)
    ).all()

    return memberships


# 8. Remove a team member from a project
@router.delete(
    "/{project_id}/members/{user_id}"
)
def remove_project_member(
    project_id: int,
    user_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    project = get_project_or_404(db, project_id)

    if not can_manage_project(current_user, project):
        raise HTTPException(
            status_code=403,
            detail="You cannot manage this project's members"
        )

    if user_id == project.owner_id:
        raise HTTPException(
            status_code=400,
            detail="The project owner cannot be removed from the project"
        )

    membership = db.get(
        ProjectMember,
        (project_id, user_id)
    )

    if membership is None:
        raise HTTPException(
            status_code=404,
            detail="Project membership not found"
        )

    db.delete(membership)

    record_activity(
    db,
    action="Member Removed",
    description=f"Removed user ID {user_id} from project: {project.name}",
    user_id=current_user.id,
    project_id=project.id,
    )
    db.commit()

    return {
        "message": "Project member removed successfully",
        "project_id": project_id,
        "user_id": user_id
    }
