import csv
from io import StringIO
from pathlib import Path

from fastapi.testclient import TestClient

from taskflow.api.app import create_app


def test_workload_report_and_csv(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path)) as client:
        project = client.post("/api/projects", json={"title": "Проект"}).json()
        url = f"/api/projects/{project['id']}"
        assert client.get(f"{url}/report").json() == {"assignees": [], "stages": [], "waves": []}
        assert client.post(f"{url}/tasks", json={
            "id": "a", "title": "Первая", "hours": 1.5, "assignee": "=Анна", "stage": "Этап",
        }).status_code == 201
        assert client.post(f"{url}/tasks", json={
            "id": "b", "title": "Вторая", "hours": 2, "assignee": "=Анна", "stage": "Этап",
            "depends_on": ["a"],
        }).status_code == 201
        report = client.get(f"{url}/report")
        assert report.status_code == 200
        assert report.json() == {
            "assignees": [{"group": "=Анна", "tasks": 2, "hours": 3.5}],
            "stages": [{"group": "Этап", "tasks": 2, "hours": 3.5}],
            "waves": [
                {"group": "1", "tasks": 1, "hours": 1.5},
                {"group": "2", "tasks": 1, "hours": 2.0},
            ],
        }
        exported = client.get(f"{url}/report.csv")
        assert exported.status_code == 200
        assert exported.headers["Content-Type"].startswith("text/csv")
        assert exported.headers["Content-Disposition"].endswith('-report.csv"')
        rows = list(csv.DictReader(StringIO(exported.content.decode("utf-8-sig"))))
        assert rows[0] == {"dimension": "assignee", "group": "'=Анна", "tasks": "2", "hours": "3.5"}
        assert [row["dimension"] for row in rows] == ["assignee", "stage", "wave", "wave"]


def test_project_lifecycle(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path)) as client:
        assert client.get("/api/projects").json() == []
        assert client.post("/api/projects", json={"title": " "}).status_code == 422
        response = client.post("/api/projects", json={"title": "Сайт"})
        assert response.status_code == 201
        project_id = response.json()["id"]
        url = f"/api/projects/{project_id}"
        assert client.get("/api/projects").json() == [{"id": project_id, "title": "Сайт"}]
        assert client.put(url, json={"title": "Запуск"}).json()["title"] == "Запуск"
        assert client.delete(url).status_code == 204
        assert client.get(url).status_code == 404
        assert client.get("/openapi.json").status_code == 200


def test_task_changes_plan_and_failed_edits(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path)) as client:
        project = client.post("/api/projects", json={"title": "Проект"}).json()
        url = f"/api/projects/{project['id']}"
        tasks = f"{url}/tasks"
        a = {"id": "a", "title": "Подготовить", "hours": 3}
        b = {"id": "b", "title": "Запустить", "hours": 2, "depends_on": ["a"]}
        assert client.post(tasks, json=a).status_code == 201
        assert client.post(tasks, json=a).status_code == 409
        assert client.post(tasks, json=b).status_code == 201
        assert client.get(f"{url}/plan").json() == {
            "order": ["a", "b"],
            "waves": [["a"], ["b"]],
            "duration_hours": 5.0,
            "critical_path": ["a", "b"],
        }

        before = client.get(url).json()
        cycle = client.put(f"{tasks}/a", json={**a, "depends_on": ["b"]})
        assert cycle.status_code == 409
        assert cycle.json()["cycle"] == ["a", "b", "a"]
        assert client.delete(f"{tasks}/a").status_code == 422
        assert client.get(url).json() == before

        updated = client.put(f"{tasks}/b", json={**b, "hours": 4})
        assert updated.status_code == 200
        assert client.get(f"{url}/plan").json()["duration_hours"] == 7.0
        assert client.delete(f"{tasks}/b").status_code == 200
        assert client.delete(f"{tasks}/b").status_code == 404


def test_import_and_export_toml(tmp_path: Path) -> None:
    example = Path(__file__).resolve().parents[1] / "examples" / "project.toml"
    headers = {"Content-Type": "text/plain"}
    with TestClient(create_app(tmp_path)) as client:
        url = "/api/projects/import"
        assert client.post(url, content="title = [", headers=headers).status_code == 422
        imported = client.post(url, content=example.read_bytes(), headers=headers)
        assert imported.status_code == 201
        project = imported.json()
        exported = client.get(f"/api/projects/{project['id']}/export")
        assert exported.status_code == 200
        assert ".toml" in exported.headers["Content-Disposition"]
        restored = client.post(url, content=exported.content, headers=headers)
        assert restored.status_code == 201
        assert restored.json()["tasks"] == project["tasks"]


def test_task_query_keeps_id_that_would_be_normalized_in_url_path(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path)) as client:
        project = client.post("/api/projects", json={"title": "Проект"}).json()
        tasks = f"/api/projects/{project['id']}/tasks"
        assert client.post(tasks, json={"id": "..", "title": "Задача", "hours": 1}).status_code == 201
        edited = client.put(tasks, params={"task_id": ".."}, json={"title": "Новая", "hours": 2})
        assert edited.status_code == 200
        assert edited.json()["tasks"][0]["id"] == ".."
        removed = client.delete(tasks, params={"task_id": ".."})
        assert removed.status_code == 200
        assert removed.json()["tasks"] == []
