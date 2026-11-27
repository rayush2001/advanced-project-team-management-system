
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.db.session import get_db
from app.db.models import Role, User

from app.schemas.user import (
    UserRead,
    UserUpdate,
    UserStatusUpdate,
    UserRoleUpdate,
    UserListResponse
)


router = APIRouter(
    prefix="/users",
    tags=["User Management"]
)


# --------------------------------------------------
# Helper functions
# --------------------------------------------------

def require_admin_or_manager(current_user: User):
    if current_user.role.name not in ["Admin", "Project Manager"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admins and Project Managers can access this resource"
        )


def require_admin(current_user: User):
    if current_user.role.name != "Admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admins can perform this operation"
        )


def get_active_admin_count(db: Session) -> int:
    return db.scalar(
        select(func.count(User.id))
        .join(Role)
        .where(
            Role.name == "Admin",
            User.is_active.is_(True)
        )
    ) or 0


# --------------------------------------------------
# 1. List users
# --------------------------------------------------

@router.get("/", response_model=UserListResponse)
def list_users(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    search: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    role_name: str | None = Query(default=None)
):
    require_admin_or_manager(current_user)

    filters = []

    if search:
        search_term = f"%{search.strip()}%"
        filters.append(
            or_(
                User.full_name.ilike(search_term),
                User.email.ilike(search_term)
            )
        )

    if is_active is not None:
        filters.append(User.is_active == is_active)

    if role_name:
        filters.append(
            User.role.has(Role.name == role_name)
        )

    total = db.scalar(
        select(func.count(User.id)).where(*filters)
    ) or 0

    users = db.scalars(
        select(User)
        .options(joinedload(User.role))
        .where(*filters)
        .order_by(User.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": users,
        "total": total,
        "page": page,
        "page_size": page_size
    }


# --------------------------------------------------
# 2. Get individual user
# --------------------------------------------------

@router.get("/{user_id}", response_model=UserRead)
def get_user(
    user_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    if (
        current_user.id != user_id
        and current_user.role.name not in ["Admin", "Project Manager"]
    ):
        raise HTTPException(
            status_code=403,
            detail="You cannot view this user's information"
        )

    user = db.scalar(
        select(User)
        .options(joinedload(User.role))
        .where(User.id == user_id)
    )

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    return user


# --------------------------------------------------
# 3. Update user profile
# --------------------------------------------------

@router.put("/{user_id}", response_model=UserRead)
def update_user(
    user_id: int,
    user_data: UserUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    is_admin = current_user.role.name == "Admin"

    if current_user.id != user_id and not is_admin:
        raise HTTPException(
            status_code=403,
            detail="You can only update your own profile"
        )

    user = db.scalar(
        select(User)
        .options(joinedload(User.role))
        .where(User.id == user_id)
    )

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    update_data = user_data.model_dump(exclude_unset=True)

    if "email" in update_data:
        existing_email = db.scalar(
            select(User).where(
                User.email == update_data["email"],
                User.id != user_id
            )
        )

        if existing_email:
            raise HTTPException(
                status_code=409,
                detail="Email is already registered"
            )

    for field, value in update_data.items():
        setattr(user, field, value)

    db.commit()
    db.refresh(user)

    return user


# --------------------------------------------------
# 4. Activate or deactivate a user
# --------------------------------------------------

@router.patch("/{user_id}/status", response_model=UserRead)
def update_user_status(
    user_id: int,
    status_data: UserStatusUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    require_admin(current_user)

    user = db.scalar(
        select(User)
        .options(joinedload(User.role))
        .where(User.id == user_id)
    )

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    if user.id == current_user.id and not status_data.is_active:
        raise HTTPException(
            status_code=400,
            detail="You cannot deactivate your own Admin account"
        )

    if (
        user.role.name == "Admin"
        and user.is_active
        and not status_data.is_active
        and get_active_admin_count(db) <= 1
    ):
        raise HTTPException(
            status_code=409,
            detail="Cannot deactivate the last active Admin"
        )

    user.is_active = status_data.is_active

    db.commit()
    db.refresh(user)

    return user


# --------------------------------------------------
# 5. Change user role
# --------------------------------------------------

@router.patch("/{user_id}/role", response_model=UserRead)
def update_user_role(
    user_id: int,
    role_data: UserRoleUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    require_admin(current_user)

    user = db.scalar(
        select(User)
        .options(joinedload(User.role))
        .where(User.id == user_id)
    )

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    new_role = db.scalar(
        select(Role).where(Role.name == role_data.role_name)
    )

    if new_role is None:
        raise HTTPException(
            status_code=404,
            detail="Role not found"
        )

    if (
        user.role.name == "Admin"
        and new_role.name != "Admin"
        and user.is_active
        and get_active_admin_count(db) <= 1
    ):
        raise HTTPException(
            status_code=409,
            detail="Cannot change the role of the last active Admin"
        )

    user.role_id = new_role.id

    db.commit()
    db.refresh(user)

    return user


# --------------------------------------------------
# 6. List available roles
# --------------------------------------------------

@router.get("/roles/list", response_model=list)
def list_roles(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    require_admin(current_user)

    return db.scalars(
        select(Role).order_by(Role.id)
    ).all()
