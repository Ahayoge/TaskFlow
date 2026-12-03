"""Файловое хранилище проектов."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import IO
from uuid import UUID, uuid4

from taskflow.core.exceptions import TaskFlowError
from taskflow.storage.project import Project, parse_project, project_data


class ProjectNotFoundError(TaskFlowError):
    def __init__(self, project_id: UUID) -> None:
        self.project_id = project_id
        super().__init__(f"Проект {project_id} не найден")


class ProjectStorageError(TaskFlowError):
    """Хранилище не смогло прочитать или изменить данные."""


@contextmanager
def atomic_write(path: Path) -> Iterator[IO[str]]:
    """Подменяет файл только после успешной записи и закрытия временного файла."""
    temp_path: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
        ) as stream:
            temp_path = Path(stream.name)
            yield stream.file
        temp_path.replace(path)
        temp_path = None
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


class ProjectRepository:
    """Хранит один JSON-файл на проект. Идентификаторы не зависят от названий."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def _path(self, project_id: UUID) -> Path:
        return self._directory / f"{project_id.hex}.json"

    def create(self, project: Project) -> UUID:
        project_id = uuid4()
        self._write(project_id, project)
        return project_id

    def _write(self, project_id: UUID, project: Project) -> None:
        try:
            self._directory.mkdir(parents=True, exist_ok=True)
            with atomic_write(self._path(project_id)) as stream:
                json.dump(project_data(project), stream, ensure_ascii=False, indent=2)
                stream.write("\n")
        except (OSError, UnicodeError) as exc:
            raise ProjectStorageError(f"Не удалось сохранить проект {project_id}") from exc

    def get(self, project_id: UUID) -> Project:
        try:
            source = self._path(project_id).read_text(encoding="utf-8")
            return parse_project(json.loads(source))
        except FileNotFoundError as exc:
            raise ProjectNotFoundError(project_id) from exc
        except (OSError, ValueError, RecursionError, TaskFlowError) as exc:
            raise ProjectStorageError(f"Не удалось прочитать проект {project_id}") from exc

    def list_ids(self) -> list[UUID]:
        ids: list[UUID] = []
        try:
            for path in self._directory.iterdir():
                if path.suffix != ".json" or not path.is_file():
                    continue
                try:
                    project_id = UUID(path.stem)
                except ValueError:
                    continue
                if path.stem == project_id.hex:
                    ids.append(project_id)
        except FileNotFoundError:
            pass
        except OSError as exc:
            raise ProjectStorageError("Не удалось получить список проектов") from exc
        return sorted(ids)

    def save(self, project_id: UUID, project: Project) -> None:
        try:
            self._path(project_id).stat()
        except FileNotFoundError as exc:
            raise ProjectNotFoundError(project_id) from exc
        except OSError as exc:
            raise ProjectStorageError(f"Не удалось открыть проект {project_id}") from exc
        self._write(project_id, project)

    def delete(self, project_id: UUID) -> None:
        try:
            self._path(project_id).unlink()
        except FileNotFoundError as exc:
            raise ProjectNotFoundError(project_id) from exc
        except OSError as exc:
            raise ProjectStorageError(f"Не удалось удалить проект {project_id}") from exc
