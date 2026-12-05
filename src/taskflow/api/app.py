"""Сборка HTTP API и команда локального запуска."""

from collections.abc import Callable
from dataclasses import replace
from math import isfinite
from pathlib import Path
from threading import Lock
from typing import Annotated
from uuid import UUID

import uvicorn
from fastapi import Body, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse

from taskflow.api.schemas import (
    PlanView,
    ProjectSummary,
    ProjectView,
    ProjectWrite,
    TaskCreate,
    TaskWrite,
)
from taskflow.core.exceptions import (
    CyclicDependencyError,
    DuplicateTaskError,
    TaskFlowError,
    UnknownTaskError,
)
from taskflow.core.graph import TaskGraph
from taskflow.core.iterators import WaveIterator
from taskflow.core.scheduler import critical_path
from taskflow.core.reports import WorkloadReport, report_csv, workload_report
from taskflow.storage.project import Project, project_data
from taskflow.storage.repository import ProjectNotFoundError, ProjectRepository, ProjectStorageError
from taskflow.storage.toml_format import export_toml, import_toml


def _project_view(project_id: UUID, project: Project) -> ProjectView:
    return ProjectView(
        id=project_id,
        title=project.title,
        tasks=[TaskCreate(**task) for task in project_data(project)["tasks"]],
    )


def _handle_domain_error(_request: Request, error: Exception) -> JSONResponse:
    if isinstance(error, ProjectStorageError):
        return JSONResponse({"detail": "Ошибка хранилища проектов"}, status_code=500)
    if isinstance(error, ProjectNotFoundError) or (
        isinstance(error, UnknownTaskError) and error.referenced_by is None
    ):
        return JSONResponse({"detail": str(error)}, status_code=404)
    if isinstance(error, CyclicDependencyError):
        return JSONResponse({"detail": str(error), "cycle": error.cycle}, status_code=409)
    if isinstance(error, DuplicateTaskError):
        return JSONResponse({"detail": str(error)}, status_code=409)
    return JSONResponse({"detail": str(error)}, status_code=422)


def create_app(data_directory: Path = Path("data")) -> FastAPI:
    app = FastAPI(title="TaskFlow")
    app.add_exception_handler(TaskFlowError, _handle_domain_error)
    repository = ProjectRepository(data_directory)
    # Сериализуем операции чтения с правкой и записью в одном процессе API.
    projects_lock = Lock()

    @app.get("/api/projects")
    def list_projects() -> list[ProjectSummary]:
        with projects_lock:
            return [
                ProjectSummary(id=project_id, title=repository.get(project_id).title)
                for project_id in repository.list_ids()
            ]

    @app.post("/api/projects", status_code=201)
    def create_project(body: ProjectWrite) -> ProjectView:
        project = Project(body.title)
        with projects_lock:
            project_id = repository.create(project)
        return _project_view(project_id, project)

    @app.post("/api/projects/import", status_code=201)
    def import_project(source: Annotated[str, Body(media_type="text/plain")]) -> ProjectView:
        project = import_toml(source)
        with projects_lock:
            project_id = repository.create(project)
        return _project_view(project_id, project)

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: UUID) -> ProjectView:
        with projects_lock:
            project = repository.get(project_id)
        return _project_view(project_id, project)

    @app.put("/api/projects/{project_id}")
    def rename_project(project_id: UUID, body: ProjectWrite) -> ProjectView:
        with projects_lock:
            project = replace(repository.get(project_id), title=body.title)
            repository.save(project_id, project)
        return _project_view(project_id, project)

    @app.delete("/api/projects/{project_id}", status_code=204)
    def delete_project(project_id: UUID) -> Response:
        with projects_lock:
            repository.delete(project_id)
        return Response(status_code=204)

    @app.get("/api/projects/{project_id}/export", response_class=PlainTextResponse)
    def export_project(project_id: UUID) -> PlainTextResponse:
        with projects_lock:
            project = repository.get(project_id)
        return PlainTextResponse(
            export_toml(project),
            headers={"Content-Disposition": f'attachment; filename="{project_id}.toml"'},
        )

    def edit_tasks(project_id: UUID, edit: Callable[[TaskGraph], None]) -> ProjectView:
        with projects_lock:
            project = repository.get(project_id)
            graph = project.graph()
            edit(graph)
            updated = Project(project.title, graph.tasks())
            repository.save(project_id, updated)
        return _project_view(project_id, updated)

    @app.post("/api/projects/{project_id}/tasks", status_code=201)
    def create_task(project_id: UUID, body: TaskCreate) -> ProjectView:
        return edit_tasks(project_id, lambda graph: graph.add_task(body.to_task(body.id)))

    @app.put("/api/projects/{project_id}/tasks/{task_id:path}")
    @app.put("/api/projects/{project_id}/tasks")
    def update_task(project_id: UUID, task_id: str, body: TaskWrite) -> ProjectView:
        return edit_tasks(project_id, lambda graph: graph.replace_task(body.to_task(task_id)))

    @app.delete("/api/projects/{project_id}/tasks/{task_id:path}")
    @app.delete("/api/projects/{project_id}/tasks")
    def delete_task(project_id: UUID, task_id: str) -> ProjectView:
        return edit_tasks(project_id, lambda graph: graph.remove_task(task_id))

    @app.get("/api/projects/{project_id}/plan")
    def get_plan(project_id: UUID) -> PlanView:
        with projects_lock:
            project = repository.get(project_id)
        graph = project.graph()
        duration, path = critical_path(graph)
        if not isfinite(duration):
            raise HTTPException(422, "Суммарная длительность проекта слишком велика")
        return PlanView(
            order=graph.topological_order(),
            waves=list(WaveIterator(graph)),
            duration_hours=duration,
            critical_path=path,
        )

    @app.get("/api/projects/{project_id}/report", response_model=None)
    def get_report(project_id: UUID) -> WorkloadReport:
        with projects_lock:
            project = repository.get(project_id)
        return workload_report(project.graph())

    @app.get("/api/projects/{project_id}/report.csv")
    def download_report(project_id: UUID) -> Response:
        return Response(
            "\ufeff" + report_csv(get_report(project_id)),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{project_id}-report.csv"'},
        )

    return app


def main() -> None:
    uvicorn.run(create_app(), host="127.0.0.1", port=8000)
