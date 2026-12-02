from dataclasses import replace

import pytest

from taskflow.core.exceptions import (
    CyclicDependencyError,
    DuplicateTaskError,
    UnknownTaskError,
)
from taskflow.core.graph import TaskGraph
from taskflow.core.models import Task


def make_task(task_id: str, *dependencies: str) -> Task:
    return Task(task_id, task_id, 1, depends_on=frozenset(dependencies))


def test_topological_order() -> None:
    graph = TaskGraph([
        make_task("finish", "left", "right"),
        make_task("left", "start"),
        make_task("right", "start"),
        make_task("start"),
        make_task("independent"),
    ])
    order = graph.topological_order()
    assert set(order) == {"start", "left", "right", "finish", "independent"}
    for branch in ("left", "right"):
        assert order.index("start") < order.index(branch) < order.index("finish")
    assert TaskGraph().topological_order() == []


def test_missing_dependency_rolls_back_removal() -> None:
    graph = TaskGraph([make_task("a"), make_task("b", "a")])
    with pytest.raises(UnknownTaskError) as error:
        graph.remove_task("a")
    assert error.value.task_id == "a"
    assert error.value.referenced_by == "b"
    assert graph.topological_order() == ["a", "b"]


def test_cycle_reports_path_and_rolls_back_edits() -> None:
    original = make_task("b")
    graph = TaskGraph([make_task("a", "b"), original, make_task("c", "b")])
    with pytest.raises(CyclicDependencyError) as error, graph.transaction():
        graph.replace_task(replace(original, depends_on=frozenset({"c"})))
        graph.add_task(make_task("extra"))
    assert error.value.cycle == ["b", "c", "b"]
    assert graph.get_task("b") == original
    with pytest.raises(UnknownTaskError):
        graph.get_task("extra")


def test_batch_accepts_forward_reference_and_nested_rollback() -> None:
    graph = TaskGraph()
    with graph.transaction():
        graph.add_task(make_task("b", "a"))
        with pytest.raises(DuplicateTaskError), graph.transaction():
            graph.add_task(make_task("temporary"))
            graph.add_task(make_task("b"))
        graph.add_task(make_task("a"))
    assert graph.topological_order() == ["a", "b"]


def test_duplicate_ids_rejected_on_construction() -> None:
    with pytest.raises(DuplicateTaskError):
        TaskGraph([make_task("a"), make_task("a")])
