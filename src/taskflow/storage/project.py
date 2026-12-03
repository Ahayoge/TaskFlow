"""Общий формат данных проекта для JSON и TOML."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import TypedDict, cast

from taskflow.core.exceptions import TaskFlowError
from taskflow.core.graph import TaskGraph
from taskflow.core.models import Task


class ProjectFormatError(TaskFlowError):
    """Документ проекта содержит данные неверного формата."""


@dataclass(frozen=True, slots=True)
class Project:
    title: str
    tasks: tuple[Task, ...] = ()

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ProjectFormatError("Название проекта не может быть пустым")
        self.graph()

    def graph(self) -> TaskGraph:
        return TaskGraph(self.tasks)


class TaskData(TypedDict):
    id: str
    title: str
    hours: float
    assignee: str
    stage: str
    depends_on: list[str]


class ProjectData(TypedDict):
    title: str
    tasks: list[TaskData]


def project_data(project: Project) -> ProjectData:
    return {
        "title": project.title,
        "tasks": [
            {
                "id": task.id,
                "title": task.title,
                "hours": task.hours,
                "assignee": task.assignee,
                "stage": task.stage,
                "depends_on": sorted(task.depends_on),
            }
            for task in project.tasks
        ],
    }


def _table(value: object, location: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ProjectFormatError(f"{location}: ожидался объект")
    return cast(dict[str, object], value)


def _string(table: dict[str, object], key: str, location: str) -> str:
    value = table.get(key)
    if not isinstance(value, str):
        raise ProjectFormatError(f"{location}.{key}: ожидалась строка")
    return value


def _iter_tasks(value: object) -> Iterator[Task]:
    if not isinstance(value, list):
        raise ProjectFormatError("tasks: ожидался список задач")
    for index, item in enumerate(cast(list[object], value), start=1):
        location = f"Задача №{index}"
        table = _table(item, location)
        hours = table.get("hours")
        if isinstance(hours, bool) or not isinstance(hours, (int, float)):
            raise ProjectFormatError(f"{location}.hours: ожидалось число")
        try:
            duration = float(hours)
        except OverflowError as exc:
            raise ProjectFormatError(f"{location}.hours: слишком большое число") from exc
        raw_dependencies = table.get("depends_on", [])
        if not isinstance(raw_dependencies, list):
            raise ProjectFormatError(f"{location}.depends_on: ожидался список строк")
        dependencies: set[str] = set()
        for dependency in cast(list[object], raw_dependencies):
            if not isinstance(dependency, str):
                raise ProjectFormatError(f"{location}.depends_on: ожидался список строк")
            dependencies.add(dependency)
        yield Task(
            id=_string(table, "id", location),
            title=_string(table, "title", location),
            hours=duration,
            assignee=_string({"assignee": "unassigned", **table}, "assignee", location),
            stage=_string({"stage": "general", **table}, "stage", location),
            depends_on=frozenset(dependencies),
        )


def parse_project(value: object) -> Project:
    table = _table(value, "Проект")
    return Project(
        title=_string(table, "title", "Проект"),
        tasks=tuple(_iter_tasks(table.get("tasks", []))),
    )
