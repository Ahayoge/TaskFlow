import pytest

from taskflow.core.graph import TaskGraph
from taskflow.core.iterators import WaveIterator
from taskflow.core.models import Task
from taskflow.core.scheduler import critical_path


def task(task_id: str, hours: float, *dependencies: str) -> Task:
    return Task(task_id, task_id, hours, depends_on=frozenset(dependencies))


def test_waves_follow_dependency_depth() -> None:
    graph = TaskGraph([
        task("finish", 1, "review", "start"),
        task("review", 1, "start"),
        task("start", 8),
        task("independent", 12),
    ])
    waves = WaveIterator(graph)
    assert iter(waves) is waves
    assert next(waves) == ("start", "independent")
    assert list(waves) == [("review",), ("finish",)]
    with pytest.raises(StopIteration):
        next(waves)


def test_wave_iterator_keeps_snapshot() -> None:
    graph = TaskGraph([task("start", 1)])
    waves = WaveIterator(graph)
    graph.add_task(task("later", 1, "start"))
    assert list(waves) == [("start",)]


def test_critical_path_uses_hours_and_all_dependencies() -> None:
    graph = TaskGraph([
        task("finish", 0, "fast", "slow"),
        task("fast", 1, "middle"),
        task("slow", 6, "start"),
        task("middle", 1, "start"),
        task("start", 2),
        task("unrelated", 7),
    ])
    assert critical_path(graph) == (8.0, ("start", "slow", "finish"))


def test_critical_path_ends_at_terminal_task_when_hours_tie() -> None:
    graph = TaskGraph([task("end", 0, "y", "z"), task("y", 2), task("z", 3)])
    assert critical_path(graph) == (3.0, ("z", "end"))


def test_empty_project_has_no_waves_or_critical_path() -> None:
    graph = TaskGraph()
    assert list(WaveIterator(graph)) == []
    assert critical_path(graph) == (0.0, ())
