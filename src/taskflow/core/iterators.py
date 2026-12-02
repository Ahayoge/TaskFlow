"""Итераторы по плану проекта."""

from collections.abc import Iterator

from taskflow.core.graph import TaskGraph


class WaveIterator(Iterator[tuple[str, ...]]):
    """Выдаёт группы задач по глубине зависимостей в графе.

    Состав волн фиксируется при создании итератора. Номер волны отражает
    порядок зависимостей и не учитывает длительность задач.
    """

    def __init__(self, graph: TaskGraph) -> None:
        levels: dict[str, int] = {}
        waves: list[list[str]] = []
        for task_id in graph.topological_order():
            dependencies = graph.get_task(task_id).depends_on
            level = 1 + max((levels[dep] for dep in dependencies), default=-1)
            levels[task_id] = level
            if level == len(waves):
                waves.append([])
            waves[level].append(task_id)
        self._waves = iter(waves)

    def __next__(self) -> tuple[str, ...]:
        return tuple(next(self._waves))
