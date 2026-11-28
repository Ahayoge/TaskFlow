from __future__ import annotations

import dataclasses

import pytest

from conftest import make_task
from taskflow.core.exceptions import (
    CyclicDependencyError,
    DuplicateTaskError,
    InvalidTaskError,
    TaskFlowError,
    UnknownTaskError,
)
from taskflow.core.models import Task


def test_defaults() -> None:
    task = Task("a", "A", 2.0)
    assert task.assignee == "unassigned"
    assert task.stage == "general"
    assert task.depends_on == frozenset()


def test_task_is_immutable_and_hashable() -> None:
    task = make_task("a", deps=["b"])
    with pytest.raises(dataclasses.FrozenInstanceError):
        task.hours = 2.0  # type: ignore[misc]
    assert {task, make_task("a", deps=["b"])} == {task}


def test_replace_creates_new_task() -> None:
    task = make_task("a", hours=1)
    changed = dataclasses.replace(task, hours=5)
    assert task.hours == 1
    assert changed.hours == 5


def test_edges() -> None:
    task = make_task("a", deps=["b", "c"])
    assert task.edges() == {("a", "b"), ("a", "c")}


@pytest.mark.parametrize(
    ("task_id", "title", "hours"),
    [
        ("", "A", 1.0),
        ("with space", "A", 1.0),
        ("a", "   ", 1.0),
        ("a", "A", -1.0),
        ("a", "A", float("nan")),
        ("a", "A", float("inf")),
    ],
)
def test_invalid_task(task_id: str, title: str, hours: float) -> None:
    with pytest.raises(InvalidTaskError):
        Task(task_id, title, hours)


def test_self_dependency_rejected() -> None:
    with pytest.raises(InvalidTaskError, match="самой себя"):
        make_task("a", deps=["a"])


@pytest.mark.parametrize(
    "error",
    [
        InvalidTaskError("x"),
        DuplicateTaskError("a"),
        UnknownTaskError("a"),
        CyclicDependencyError(["a", "b", "a"]),
    ],
)
def test_all_errors_are_taskflow_errors(error: Exception) -> None:
    assert isinstance(error, TaskFlowError)


def test_error_messages() -> None:
    assert "a" in str(DuplicateTaskError("a"))
    unknown = UnknownTaskError("ghost", referenced_by="a")
    assert unknown.task_id == "ghost"
    assert "ghost" in str(unknown) and "'a'" in str(unknown)
    cycle = CyclicDependencyError(["a", "b", "a"])
    assert cycle.cycle == ["a", "b", "a"]
    assert "a -> b -> a" in str(cycle)
