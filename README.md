# TaskFlow

Планировщик проектов с зависимостями между задачами.

Пользователь описывает задачи проекта: оценку в часах, исполнителя, этап и зависимости.
TaskFlow проверяет граф зависимостей, строит порядок выполнения, разбивает задачи на «волны»,
которые можно делать параллельно, считает критический путь и строит отчёты по нагрузке.

Состав: бэкенд на Python (FastAPI) и веб-интерфейс на React.

> Проект в разработке.

## Разработка

Нужен Python 3.11+.

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows; в Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
pytest
mypy
```

## Структура

```
src/taskflow/
  core/
    models.py      Task — неизменяемая задача
    exceptions.py  иерархия исключений TaskFlowError
tests/
```
