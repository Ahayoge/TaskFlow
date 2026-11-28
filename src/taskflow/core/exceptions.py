"""Иерархия собственных исключений TaskFlow.

Все ошибки предметной области наследуются от :class:`TaskFlowError`,
поэтому вызывающий код может перехватить их одним ``except``,
а при необходимости обработать конкретный случай отдельно
(например, показать пользователю путь цикла для :class:`CyclicDependencyError`).
"""

from __future__ import annotations


class TaskFlowError(Exception):
    """Базовое исключение для всех ошибок TaskFlow."""


class InvalidTaskError(TaskFlowError):
    """Некорректные данные одной задачи (пустой id, отрицательная оценка и т. п.)."""


class DuplicateTaskError(TaskFlowError):
    """Попытка добавить задачу с уже существующим id."""

    def __init__(self, task_id: str) -> None:
        self.task_id = task_id
        super().__init__(f"задача '{task_id}' уже существует")


class UnknownTaskError(TaskFlowError):
    """Ссылка на задачу, которой нет в проекте."""

    def __init__(self, task_id: str, referenced_by: str | None = None) -> None:
        self.task_id = task_id
        self.referenced_by = referenced_by
        if referenced_by is None:
            message = f"задача '{task_id}' не найдена"
        else:
            message = f"задача '{referenced_by}' зависит от несуществующей задачи '{task_id}'"
        super().__init__(message)


class CyclicDependencyError(TaskFlowError):
    """В графе зависимостей обнаружен цикл.

    Атрибут ``cycle`` хранит путь цикла, первый и последний элементы которого
    совпадают: ``["a", "b", "c", "a"]`` означает «a зависит от b, b от c, c от a».
    """

    def __init__(self, cycle: list[str]) -> None:
        self.cycle = cycle
        super().__init__("циклическая зависимость: " + " -> ".join(cycle))
