"""Модели предметной области."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from taskflow.core.exceptions import InvalidTaskError

#: Ребро графа «задача -> её зависимость». Кортеж неизменяем и хешируем,
#: поэтому рёбра можно складывать в ``set`` и сравнивать между собой.
Edge = tuple[str, str]


@dataclass(frozen=True, slots=True)
class Task:
    """Одна задача проекта.

    Класс неизменяемый (``frozen=True``): чтобы «изменить» задачу, создаётся
    новый экземпляр через :func:`dataclasses.replace`. Благодаря этому снимок
    графа — это поверхностная копия словаря, а не глубокая копия всех задач.
    """

    id: str
    title: str
    hours: float
    assignee: str = "unassigned"
    stage: str = "general"
    depends_on: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        if not self.id or any(ch.isspace() for ch in self.id):
            raise InvalidTaskError(f"некорректный id задачи: {self.id!r} (пустой или с пробелами)")
        if not self.title.strip():
            raise InvalidTaskError(f"задача '{self.id}': пустое название")
        if not math.isfinite(self.hours) or self.hours < 0:
            raise InvalidTaskError(
                f"задача '{self.id}': оценка должна быть неотрицательным числом, получено {self.hours}"
            )
        if self.id in self.depends_on:
            raise InvalidTaskError(f"задача '{self.id}' не может зависеть от самой себя")

    def edges(self) -> set[Edge]:
        """Рёбра «эта задача -> зависимость» для всех зависимостей задачи."""
        return {(self.id, dep) for dep in self.depends_on}
