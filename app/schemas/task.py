
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.db.models.task import TaskStatus, TaskPriority


class TaskCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str | None = None
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: date | None = None
    project_id: int = Field(gt=0)
    assigned_to: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_title(self):
        self.title = self.title.strip()

        if len(self.title) < 2:
            raise ValueError("Task title must contain at least 2 characters")

        return self


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = None
    priority: TaskPriority | None = None
    due_date: date | None = None

    @model_validator(mode="after")
    def validate_title(self):
        if self.title is not None:
            self.title = self.title.strip()

            if len(self.title) < 2:
                raise ValueError(
                    "Task title must contain at least 2 characters"
                )

        return self


class TaskAssignmentUpdate(BaseModel):
    assigned_to: int | None = Field(default=None, gt=0)


class TaskStatusUpdate(BaseModel):
    status: TaskStatus


class TaskRead(BaseModel):
    id: int
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None
    project_id: int
    assigned_to: int | None
    created_by: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TaskListResponse(BaseModel):
    items: list[TaskRead]
    total: int
    page: int
    page_size: int
