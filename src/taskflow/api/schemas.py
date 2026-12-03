"""Входные и выходные схемы API."""

from uuid import UUID

from pydantic import BaseModel, Field

from taskflow.core.models import Task


class ProjectWrite(BaseModel):
    title: str


class TaskWrite(BaseModel):
    title: str
    hours: float = Field(ge=0, allow_inf_nan=False)
    assignee: str = "unassigned"
    stage: str = "general"
    depends_on: list[str] = Field(default_factory=list)

    def to_task(self, task_id: str) -> Task:
        return Task(
            id=task_id,
            title=self.title,
            hours=self.hours,
            assignee=self.assignee,
            stage=self.stage,
            depends_on=frozenset(self.depends_on),
        )


class TaskCreate(TaskWrite):
    id: str


class ProjectSummary(BaseModel):
    id: UUID
    title: str


class ProjectView(ProjectSummary):
    tasks: list[TaskCreate]


class PlanView(BaseModel):
    order: list[str]
    waves: list[tuple[str, ...]]
    duration_hours: float
    critical_path: tuple[str, ...]
