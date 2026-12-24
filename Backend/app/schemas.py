from datetime import date, datetime
from typing import Literal
from unicodedata import category

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from .models import PHONE_PATTERN

Role = Literal["admin", "manager", "developer"]
Priority = Literal["Low", "Medium", "High", "Critical"]
TaskStatus = Literal["Pending", "In Progress", "In Review", "Completed"]
ProjectStatus = Literal["Planning", "Active", "On Hold", "Completed"]


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class AccountInput(Input):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Registration(AccountInput):
    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)
    password: str = Field(min_length=5, max_length=128)

    @field_validator("password")
    @classmethod
    def require_strong_password(cls, password: str) -> str:
        if not (
            any(char.isupper() for char in password)
            and any("0" <= char <= "9" for char in password)
            and any(category(char)[0] in "PS" for char in password)
        ):
            raise ValueError(
                "Use an uppercase letter, a number, and a special character"
            )
        return password


class Login(Input):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserCreate(AccountInput):
    role: Role = "developer"


class UserUpdate(Input):
    name: str = Field(min_length=2, max_length=100)
    role: Role
    active: bool


class ProfileUpdate(Input):
    name: str = Field(min_length=2, max_length=100)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: EmailStr
    role: Role
    active: bool
    created_at: datetime


class LoginOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"]
    user: UserOut


class ProjectInput(Input):
    name: str = Field(min_length=2, max_length=150)
    description: str = Field(default="", max_length=5000)
    manager_id: int = Field(gt=0)
    developer_ids: list[int] = Field(default_factory=list, max_length=100)
    start_date: date
    end_date: date
    status: ProjectStatus = "Planning"

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date must be on or after start date")
        return self


class ProjectOut(ProjectInput):
    id: int
    created_at: datetime
    manager_name: str
    developers: list[UserOut]
    total_tasks: int
    completed_tasks: int


class TaskInput(Input):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=5000)
    project_id: int = Field(gt=0)
    assignee_id: int = Field(gt=0)
    priority: Priority = "Medium"
    start_date: date
    due_date: date

    @model_validator(mode="after")
    def validate_dates(self):
        if self.due_date < self.start_date:
            raise ValueError("Due date must be on or after start date")
        return self


class TaskOut(TaskInput):
    id: int
    status: TaskStatus
    project_name: str
    assignee_name: str
    overdue: bool
    created_at: datetime
    updated_at: datetime


class StatusUpdate(Input):
    status: TaskStatus


class CommentInput(Input):
    body: str = Field(min_length=1, max_length=3000)


class CommentOut(BaseModel):
    id: int
    author_id: int
    author_name: str
    body: str
    created_at: datetime


class ActivityOut(BaseModel):
    id: int
    actor_name: str
    action: str
    detail: str
    created_at: datetime


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


class TeamPerformance(BaseModel):
    id: int
    name: str
    total: int
    pending: int
    in_progress: int
    in_review: int
    completed: int
    overdue: int
    completion_percentage: float


class UserCounts(BaseModel):
    total: int
    admin: int
    manager: int
    developer: int


class DashboardOut(BaseModel):
    total_projects: int
    total_tasks: int
    pending: int
    in_progress: int
    in_review: int
    completed: int
    overdue: int
    completion_percentage: float
    priorities: dict[str, int]
    team: list[TeamPerformance]
    user_counts: UserCounts | None = None
    recent_tasks: list[TaskOut]
