# -*- coding: utf-8 -*-
"""Отчёт «По исполнителям»: выполненная работа (bucket=done) по ролям."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any

from report.domain.person_sort import person_sort_key
from report.repository.executors import fetch_classified_rows
from report.repository.task_filters import fetch_filter_summary, load_task_ids_in_period
from report.rules import ROLE_ORDER

SQL_TASK_SUBJECTS = """
SELECT work_package_id, project_name, subject
FROM report.task
WHERE work_package_id = ANY(%s)
"""


def _load_task_subjects(conn, task_ids: set[int]) -> dict[int, dict[str, str]]:
    if not task_ids:
        return {}
    with conn.cursor() as cur:
        cur.execute(SQL_TASK_SUBJECTS, (list(task_ids),))
        return {
            int(wp_id): {
                "project": project or "—",
                "subject": subject or "—",
            }
            for wp_id, project, subject in cur.fetchall()
        }


def _assemble_completed_work_report(
    classified_rows: list[tuple[Any, ...]],
    subjects: dict[int, dict[str, str]],
) -> dict[str, Any]:
    """Сборка CompletedWorkReport: только bucket=done, группировка по роли."""
    by_role_data: dict[str, dict[str, Any]] = {
        role: {"all_task_ids": set(), "by_person": defaultdict(lambda: defaultdict(list))}
        for role in ROLE_ORDER
    }

    seen_assignment: set[tuple[str, str, int]] = set()
    for person, role_name, project_name, bucket, work_package_id in classified_rows:
        if bucket != "done":
            continue
        task_id = int(work_package_id)
        dedupe_key = (role_name, person, task_id)
        if dedupe_key in seen_assignment:
            continue
        seen_assignment.add(dedupe_key)

        task_info = subjects.get(task_id, {})
        project = project_name or task_info.get("project") or "—"
        subject = task_info.get("subject") or "—"

        role_entry = by_role_data[role_name]
        role_entry["all_task_ids"].add(task_id)
        items = role_entry["by_person"][person][project]
        if not any(item["id"] == task_id for item in items):
            items.append({"id": task_id, "subject": subject})

    by_role: dict[str, Any] = {}
    all_unique: set[int] = set()

    for role in ROLE_ORDER:
        role_entry = by_role_data[role]
        rows: list[dict[str, Any]] = []

        for person in sorted(role_entry["by_person"].keys(), key=person_sort_key):
            project_map = role_entry["by_person"][person]
            projects: list[dict[str, Any]] = []
            person_task_ids: list[int] = []

            for project in sorted(project_map.keys(), key=lambda name: name.lower()):
                sorted_items = sorted(project_map[project], key=lambda item: item["subject"].lower())
                ids = [item["id"] for item in sorted_items]
                person_task_ids.extend(ids)
                projects.append(
                    {
                        "project": project,
                        "items": sorted_items,
                        "task_ids": ids,
                    }
                )

            unique_ids = sorted(set(person_task_ids))
            rows.append(
                {
                    "name": person,
                    "projects": projects,
                    "totalTasks": len(unique_ids),
                    "task_ids": unique_ids,
                }
            )

        role_task_ids = role_entry["all_task_ids"]
        all_unique |= role_task_ids
        by_role[role] = {
            "total": len(role_task_ids),
            "rows": rows,
        }

    return {"total": len(all_unique), "by_role": by_role}


def fetch_completed_work_by_executor(
    conn,
    *,
    mode: str,
    from_dt: datetime,
    to_dt: datetime,
) -> dict[str, Any]:
    """GET /api/report/completed-work/executors."""
    period_ids = load_task_ids_in_period(conn, mode, from_dt, to_dt)
    classified = fetch_classified_rows(conn, period_ids, task_type=None)
    done_ids = {int(row[4]) for row in classified if row[3] == "done"}
    subjects = _load_task_subjects(conn, done_ids)
    report = _assemble_completed_work_report(classified, subjects)
    return {
        "report": report,
        "filter_summary": fetch_filter_summary(conn, mode, from_dt, to_dt, include_devops=True),
    }
