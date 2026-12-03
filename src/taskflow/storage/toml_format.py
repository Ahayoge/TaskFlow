"""Импорт и экспорт проекта в TOML."""

import json
import tomllib

from taskflow.storage.project import Project, ProjectFormatError, parse_project, project_data


def import_toml(source: str) -> Project:
    try:
        data = tomllib.loads(source)
    except (ValueError, OverflowError, RecursionError) as exc:
        raise ProjectFormatError(f"Некорректный TOML: {exc}") from exc
    return parse_project(data)


def _quote(value: str) -> str:
    # JSON и базовые строки TOML используют одинаковые escape-последовательности
    # для этого набора символов. DEL также нужно экранировать в TOML.
    return json.dumps(value, ensure_ascii=False).replace(chr(127), r"\u007F")


def export_toml(project: Project) -> str:
    data = project_data(project)
    lines = [f"title = {_quote(data['title'])}"]
    for task in data["tasks"]:
        dependencies = ", ".join(map(_quote, task["depends_on"]))
        lines.extend((
            "",
            "[[tasks]]",
            f"id = {_quote(task['id'])}",
            f"title = {_quote(task['title'])}",
            f"hours = {task['hours']!r}",
            f"assignee = {_quote(task['assignee'])}",
            f"stage = {_quote(task['stage'])}",
            f"depends_on = [{dependencies}]",
        ))
    return "\n".join(lines) + "\n"
