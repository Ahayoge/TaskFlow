"""Агрегации нагрузки по исполнителям, этапам и волнам."""

import csv
from io import StringIO
from math import isfinite
from typing import TypedDict

import pandas as pd

from taskflow.core.exceptions import TaskFlowError
from taskflow.core.graph import TaskGraph
from taskflow.core.iterators import WaveIterator


class ReportError(TaskFlowError):
    """Результат агрегации нельзя представить конечным числом."""


class ReportRow(TypedDict):
    group: str
    tasks: int
    hours: float


class WorkloadReport(TypedDict):
    assignees: list[ReportRow]
    stages: list[ReportRow]
    waves: list[ReportRow]


def _summarize(frame: pd.DataFrame, column: str) -> list[ReportRow]:
    totals = frame.groupby(column)["hours"].agg(["size", "sum"])
    rows: list[ReportRow] = []
    for group, count, duration in totals.itertuples(name=None):
        hours = float(duration)
        if not isfinite(hours):
            raise ReportError("Суммарная нагрузка группы слишком велика")
        rows.append({"group": str(group), "tasks": int(count), "hours": hours})
    return rows


def workload_report(graph: TaskGraph) -> WorkloadReport:
    wave_by_task = {
        task_id: wave
        for wave, task_ids in enumerate(WaveIterator(graph), start=1)
        for task_id in task_ids
    }
    frame = pd.DataFrame(
        [(task.assignee, task.stage, wave_by_task[task.id], task.hours) for task in graph.tasks()],
        columns=["assignee", "stage", "wave", "hours"],
    )
    return {
        "assignees": _summarize(frame, "assignee"),
        "stages": _summarize(frame, "stage"),
        "waves": _summarize(frame, "wave"),
    }


def report_csv(report: WorkloadReport) -> str:
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["dimension", "group", "tasks", "hours"])
    for dimension, rows in (
        ("assignee", report["assignees"]),
        ("stage", report["stages"]),
        ("wave", report["waves"]),
    ):
        for row in rows:
            group = row["group"]
            if group.startswith(("\t", "\r", "\n")) or group.lstrip().startswith(("=", "+", "-", "@")):
                group = "'" + group
            writer.writerow([dimension, group, row["tasks"], row["hours"]])
    return output.getvalue()
