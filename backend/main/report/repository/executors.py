# -*- coding: utf-8 -*-
"""SQL-репозиторий исполнителей × проекты."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from report.domain.person_sort import person_sort_key
from report.domain.wp_type_filter import sql_in_report_predicate, sql_join_wp_type_rule
from report.repository.task_filters import fetch_filter_summary, load_task_ids_in_period
from report.rules import ROLE_DEVELOPER, ROLE_ORDER, ROLE_TECHNOLOG, ROLE_TESTER, SUMMARY_TYPE_TABS

SQL_EXECUTOR_CLASSIFIED = f"""
WITH period_tasks AS (
    SELECT
        t.work_package_id,
        t.project_name,
        t.status_name,
        t.developer_name,
        t.technologist_name,
        t.tester_name
    FROM report.task t
    {sql_join_wp_type_rule(left_join=True)}
    WHERE t.work_package_id = ANY(%s)
      AND {sql_in_report_predicate(include_devops=True)}
      AND (%s IS NULL OR t.type_name = %s)
),
task_roles AS (
    SELECT
        pt.work_package_id,
        pt.project_name,
        pt.status_name,
        %s AS role_name,
        pt.developer_name AS person
    FROM period_tasks pt
    WHERE pt.developer_name NOT IN ('', '—')
    UNION ALL
    SELECT
        pt.work_package_id,
        pt.project_name,
        pt.status_name,
        %s AS role_name,
        trim(part) AS person
    FROM period_tasks pt,
         unnest(string_to_array(pt.technologist_name, ',')) AS part
    WHERE pt.technologist_name NOT IN ('', '—')
      AND trim(part) <> ''
    UNION ALL
    SELECT
        pt.work_package_id,
        pt.project_name,
        pt.status_name,
        %s AS role_name,
        trim(part) AS person
    FROM period_tasks pt,
         unnest(string_to_array(pt.tester_name, ',')) AS part
    WHERE pt.tester_name NOT IN ('', '—')
      AND trim(part) <> ''
),
classified AS (
    SELECT
        tr.person,
        tr.role_name,
        tr.project_name,
        tr.work_package_id,
        CASE
            WHEN tr.role_name = %s AND tr.status_name = 'Новая' THEN 'planned'
            WHEN tr.role_name = %s AND tr.status_name = 'Подготовка требований' THEN 'in_progress'
            WHEN tr.role_name = %s
                 AND EXISTS (
                     SELECT 1
                     FROM report.status_event e
                     WHERE e.work_package_id = tr.work_package_id
                       AND e.to_status = 'Требования определены'
                 )
                 AND tr.status_name <> 'Подготовка требований' THEN 'done'
            WHEN tr.role_name = %s AND tr.status_name = 'Запланирована к реализации' THEN 'planned'
            WHEN tr.role_name = %s AND tr.status_name = 'В разработке' THEN 'in_progress'
            WHEN tr.role_name = %s
                 AND EXISTS (
                     SELECT 1
                     FROM report.status_event e
                     WHERE e.work_package_id = tr.work_package_id
                       AND e.to_status = 'Разработка завершена'
                 )
                 AND tr.status_name NOT IN ('В разработке', 'Приостановлена (разработка)') THEN 'done'
            WHEN tr.role_name = %s AND tr.status_name = 'Разработка завершена' THEN 'planned'
            WHEN tr.role_name = %s AND tr.status_name = 'На проверке' THEN 'in_progress'
            WHEN tr.role_name = %s AND tr.status_name = 'Выполнена' THEN 'done'
            WHEN tr.role_name = %s
                 AND (
                     EXISTS (
                         SELECT 1
                         FROM report.status_event e
                         WHERE e.work_package_id = tr.work_package_id
                           AND e.to_status = 'Выполнена'
                     )
                     OR EXISTS (
                         SELECT 1
                         FROM report.status_event e
                         WHERE e.work_package_id = tr.work_package_id
                           AND e.from_status = 'На проверке'
                           AND e.to_status = 'В разработке'
                     )
                 ) THEN 'done'
            ELSE NULL
        END AS bucket
    FROM task_roles tr
)
SELECT person, role_name, project_name, bucket, work_package_id
FROM classified
WHERE bucket IS NOT NULL
ORDER BY person, role_name, project_name, bucket, work_package_id
"""


def _empty_role_buckets() -> dict[str, dict[str, Any]]:
    return {
        "planned": {"count": 0, "task_ids": []},
        "in_progress": {"count": 0, "task_ids": []},
        "done": {"count": 0, "task_ids": []},
    }


def _finalize_role_bucket_row(row: dict[str, Any]) -> dict[str, Any]:
    for key in ("planned", "in_progress", "done"):
        row["buckets"][key]["task_ids"] = sorted(set(row["buckets"][key]["task_ids"]))
        row["buckets"][key]["count"] = len(row["buckets"][key]["task_ids"])
    ids = (
        row["buckets"]["planned"]["task_ids"]
        + row["buckets"]["in_progress"]["task_ids"]
        + row["buckets"]["done"]["task_ids"]
    )
    row["task_ids"] = sorted(set(ids))
    row["total"] = (
        row["buckets"]["planned"]["count"]
        + row["buckets"]["in_progress"]["count"]
        + row["buckets"]["done"]["count"]
    )
    return row


def _format_roles_list(roles: set[str]) -> str:
    order = {role: index for index, role in enumerate(ROLE_ORDER)}
    return ", ".join(sorted(roles, key=lambda role: (order.get(role, 99), role)))


def _assemble_executor_rows(rows: list[tuple[Any, ...]]) -> list[dict[str, Any]]:
    person_map: dict[str, dict[str, Any]] = {}
    for person, role_name, project_name, bucket, work_package_id in rows:
        entry = person_map.setdefault(
            person,
            {"name": person, "roles": set(), "buckets": _empty_role_buckets(), "projects": {}},
        )
        entry["roles"].add(role_name)
        entry["buckets"][bucket]["task_ids"].append(int(work_package_id))
        project = entry["projects"].setdefault(
            project_name,
            {"project": project_name, "buckets": _empty_role_buckets()},
        )
        project["buckets"][bucket]["task_ids"].append(int(work_package_id))

    result: list[dict[str, Any]] = []
    for entry in person_map.values():
        projects = [
            _finalize_role_bucket_row({"project": project_row["project"], "buckets": project_row["buckets"]})
            for project_row in entry["projects"].values()
        ]
        projects = [project_row for project_row in projects if project_row["total"] > 0]
        projects.sort(key=lambda project_row: (-project_row["total"], project_row["project"]))
        row = _finalize_role_bucket_row(
            {
                "name": entry["name"],
                "roles": _format_roles_list(entry["roles"]),
                "buckets": entry["buckets"],
                "projects": projects,
            }
        )
        if row["total"] > 0:
            result.append(row)
    result.sort(key=lambda row: person_sort_key(row["name"]))
    return result


def fetch_classified_rows(conn, period_ids: set[int], task_type: str | None) -> list[tuple[Any, ...]]:
    if not period_ids:
        return []
    params = (
        list(period_ids),
        task_type,
        task_type,
        ROLE_DEVELOPER,
        ROLE_TECHNOLOG,
        ROLE_TESTER,
        ROLE_TECHNOLOG,
        ROLE_TECHNOLOG,
        ROLE_TECHNOLOG,
        ROLE_DEVELOPER,
        ROLE_DEVELOPER,
        ROLE_DEVELOPER,
        ROLE_TESTER,
        ROLE_TESTER,
        ROLE_TESTER,
        ROLE_TESTER,
    )
    with conn.cursor() as cur:
        cur.execute(SQL_EXECUTOR_CLASSIFIED, params)
        return cur.fetchall()


def _fetch_classified_rows(conn, period_ids: set[int], task_type: str | None) -> list[tuple[Any, ...]]:
    return fetch_classified_rows(conn, period_ids, task_type)


def fetch_executors_by_project(
    conn,
    *,
    mode: str,
    from_dt: datetime,
    to_dt: datetime,
) -> dict[str, Any]:
    period_ids = load_task_ids_in_period(conn, mode, from_dt, to_dt)
    executors_by_type = {
        tab_id: _assemble_executor_rows(fetch_classified_rows(conn, period_ids, task_type))
        for tab_id, task_type in SUMMARY_TYPE_TABS
    }
    return {
        "executors_by_project": executors_by_type.get("all", []),
        "executors_by_type": executors_by_type,
        "filter_summary": fetch_filter_summary(conn, mode, from_dt, to_dt, include_devops=True),
    }
