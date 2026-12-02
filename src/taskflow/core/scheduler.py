"""Расчёт срока проекта по графу зависимостей."""

from taskflow.core.graph import TaskGraph


def critical_path(graph: TaskGraph) -> tuple[float, tuple[str, ...]]:
    """Возвращает срок в часах и одну из определяющих его цепочек задач.

    Задача начинается после завершения всех зависимостей. Число задач,
    которые могут выполняться одновременно, не ограничено.
    """
    finishes: dict[str, float] = {}
    predecessors: dict[str, str | None] = {}
    internal_tasks: set[str] = set()
    for task_id in graph.topological_order():
        task = graph.get_task(task_id)
        internal_tasks.update(task.depends_on)
        predecessor = max(
            task.depends_on,
            key=lambda dep: (finishes[dep], dep),
            default=None,
        )
        predecessors[task_id] = predecessor
        start = finishes[predecessor] if predecessor is not None else 0.0
        finishes[task_id] = start + task.hours

    if not finishes:
        return 0.0, ()

    # Конец цепочки выбираем среди задач, от которых никто не зависит.
    # Это сохраняет конечные задачи с нулевой длительностью в цепочке.
    end = max(
        (task_id for task_id in finishes if task_id not in internal_tasks),
        key=lambda task_id: (finishes[task_id], task_id),
    )
    path: list[str] = []
    current: str | None = end
    while current is not None:
        path.append(current)
        current = predecessors[current]
    return finishes[end], tuple(reversed(path))
