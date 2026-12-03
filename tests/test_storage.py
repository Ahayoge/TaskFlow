from pathlib import Path

import pytest

from taskflow.core.exceptions import UnknownTaskError
from taskflow.core.models import Task
from taskflow.core.scheduler import critical_path
from taskflow.storage.project import Project, ProjectFormatError
from taskflow.storage.repository import (
    ProjectNotFoundError,
    ProjectRepository,
    ProjectStorageError,
    atomic_write,
)
from taskflow.storage.toml_format import export_toml, import_toml


def test_repository_round_trip_and_lifecycle(tmp_path: Path) -> None:
    directory = tmp_path / "data"
    repository = ProjectRepository(directory)
    assert repository.list_ids() == []
    project = Project("Первый проект", (Task("a", "Первая задача", 2.5),))
    project_id = repository.create(project)
    (directory / "unrelated.json").write_text("{}", encoding="utf-8")
    assert repository.list_ids() == [project_id]
    assert ProjectRepository(directory).get(project_id) == project

    updated = Project("Новое название", project.tasks)
    repository.save(project_id, updated)
    assert repository.get(project_id) == updated
    repository.delete(project_id)
    assert repository.list_ids() == []
    with pytest.raises(ProjectNotFoundError):
        repository.get(project_id)
    with pytest.raises(ProjectNotFoundError):
        repository.save(project_id, updated)


def test_atomic_write_preserves_existing_file_on_failure(tmp_path: Path) -> None:
    path = tmp_path / "project.json"
    path.write_text("previous", encoding="utf-8")
    with pytest.raises(RuntimeError), atomic_write(path) as stream:
        stream.write("partial")
        raise RuntimeError("write failed")
    assert path.read_text(encoding="utf-8") == "previous"
    assert list(tmp_path.iterdir()) == [path]


def test_repository_reports_corrupt_json(tmp_path: Path) -> None:
    repository = ProjectRepository(tmp_path)
    project_id = repository.create(Project("Проект"))
    (tmp_path / f"{project_id.hex}.json").write_text("{", encoding="utf-8")
    with pytest.raises(ProjectStorageError):
        repository.get(project_id)


def test_toml_example_and_round_trip() -> None:
    example = Path(__file__).resolve().parents[1] / "examples" / "project.toml"
    project = import_toml(example.read_text(encoding="utf-8"))
    assert critical_path(project.graph()) == (8.0, ("brief", "design", "publish"))
    assert import_toml(export_toml(project)) == project


def test_toml_round_trip_special_characters_and_empty_tasks() -> None:
    project = Project('Кавычки " и строка\nс DEL\x7f и эмодзи 🚀')
    assert import_toml(export_toml(project)) == project


@pytest.mark.parametrize("source", ['title = [', 'title = 1', 'title = "x"\ntasks = "bad"'])
def test_toml_rejects_invalid_documents(source: str) -> None:
    with pytest.raises(ProjectFormatError):
        import_toml(source)


def test_toml_rejects_unresolved_dependency() -> None:
    source = """
title = "Проект"
[[tasks]]
id = "a"
title = "Задача A"
hours = 1
depends_on = ["missing"]
"""
    with pytest.raises(UnknownTaskError) as error:
        import_toml(source)
    assert error.value.task_id == "missing"
