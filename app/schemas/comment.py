
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)

    @model_validator(mode="after")
    def validate_content(self):
        self.content = self.content.strip()

        if not self.content:
            raise ValueError("Comment cannot be empty")

        return self


class CommentUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)

    @model_validator(mode="after")
    def validate_content(self):
        self.content = self.content.strip()

        if not self.content:
            raise ValueError("Comment cannot be empty")

        return self


class CommentRead(BaseModel):
    id: int
    content: str
    task_id: int
    user_id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CommentListResponse(BaseModel):
    items: list[CommentRead]
    total: int
    page: int
    page_size: int
