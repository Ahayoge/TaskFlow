"""Граф задач и проверка зависимостей."""

from collections import deque
from collections.abc import Iterable, Iterator
from contextlib import contextmanager

from taskflow.core.exceptions import (
    CyclicDependencyError,
    DuplicateTaskError,
    UnknownTaskError,
)
from taskflow.core.models import Task


class TaskGraph:
    """Хранит задачи по ID и проверяет целостность после каждого пакета правок."""

    def __init__(self, tasks: Iterable[Task] = ()) -> None:
        self._tasks: dict[str, Task] = {}
        self._transaction_depth = 0
        with self.transaction():
            for task in tasks:
                self.add_task(task)

    def get_task(self, task_id: str) -> Task:
        try:
            return self._tasks[task_id]
        except KeyError:
            raise UnknownTaskError(task_id) from None

    def tasks(self) -> tuple[Task, ...]:
        """Возвращает снимок задач в порядке добавления."""
        return tuple(self._tasks.values())

    def add_task(self, task: Task) -> None:
        if task.id in self._tasks:
            raise DuplicateTaskError(task.id)
        if self._transaction_depth:
            self._tasks[task.id] = task
        else:
            with self.transaction():
                self._tasks[task.id] = task

    def replace_task(self, task: Task) -> None:
        self.get_task(task.id)
        if self._transaction_depth:
            self._tasks[task.id] = task
        else:
            with self.transaction():
                self._tasks[task.id] = task

    def remove_task(self, task_id: str) -> None:
        self.get_task(task_id)
        if self._transaction_depth:
            del self._tasks[task_id]
        else:
            with self.transaction():
                del self._tasks[task_id]

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Откатывает блок при ошибке. Вложенные блоки служат точками отката."""
        snapshot = self._tasks.copy()
        self._transaction_depth += 1
        try:
            yield
            if self._transaction_depth == 1:
                self.topological_order()
        except BaseException:
            self._tasks = snapshot
            raise
        finally:
            self._transaction_depth -= 1

    def topological_order(self) -> list[str]:
        """Возвращает ID задач в порядке, допускающем выполнение зависимостей."""
        remaining = {
            task.id: len(task.depends_on) for task in self._tasks.values()
        }
        dependents: dict[str, list[str]] = {task_id: [] for task_id in self._tasks}
        for task in self._tasks.values():
            for dependency in task.depends_on:
                if dependency not in dependents:
                    raise UnknownTaskError(dependency, referenced_by=task.id)
                dependents[dependency].append(task.id)

        ready = deque(task_id for task_id, count in remaining.items() if count == 0)
        order: list[str] = []
        while ready:
            task_id = ready.popleft()
            order.append(task_id)
            for dependent in dependents[task_id]:
                remaining[dependent] -= 1
                if remaining[dependent] == 0:
                    ready.append(dependent)

        if len(order) != len(self._tasks):
            unresolved = {task_id for task_id, count in remaining.items() if count}
            raise CyclicDependencyError(self._find_cycle(unresolved))
        return order

    def _find_cycle(self, unresolved: set[str]) -> list[str]:
        # После сортировки Кана у каждой оставшейся задачи имеется
        # зависимость среди оставшихся задач. Идём по таким рёбрам до повтора.
        task_id = min(unresolved)
        positions: dict[str, int] = {}
        path: list[str] = []
        while task_id not in positions:
            positions[task_id] = len(path)
            path.append(task_id)
            task_id = min(self._tasks[task_id].depends_on & unresolved)
        return path[positions[task_id]:] + [task_id]
