from __future__ import annotations

from collections.abc import Iterable

from taskflow.core.models import Task


def make_task(
    task_id: str,
    hours: float = 1.0,
    deps: Iterable[str] = (),
    assignee: str = "anna",
    stage: str = "dev",
) -> Task:
    return Task(
        id=task_id,
        title=f"Task {task_id}",
        hours=hours,
        assignee=assignee,
        stage=stage,
        depends_on=frozenset(deps),
    )
