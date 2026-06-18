# -*- coding: utf-8 -*-
"""Чтение задач, истории статусов и сырых work package."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from report.domain.dates import (
    format_created_ts_iso,
    format_iso_z,
    format_iso_z_optional,
    format_ru_date_value,
    format_status_event_timestamp,
    parse_iso_datetime,
)
from report.repository.task_filters import expand_task_ids_with_ancestors, load_task_ids_in_period
from report.rules import REPORT_WORK_PACKAGE_TYPES, STRUCTURE_TASK_TYPES, TYPE_DEVOPS_REQUEST

_TASK_SELECT = """
    SELECT
        t.work_package_id,
        t.project_name,
        t.subject,
        t.type_name,
        t.status_name,
        t.priority_name,
        t.author_name,
        t.assignee_name,
        t.developer_name,
        t.technologist_name,
        t.tester_name,
        t.project_team,
        t.parent_id,
        t.parent_subject,
        t.progress,
        t.estimated_hours,
        t.spent_hours,
        t.start_date,
        t.due_date,
        t.created_at,
        t.created_display,
        t.updated_display,
        t.description
    FROM report.task t
"""


def _load_attachments_map(
    conn,
    *,
    task_ids: set[int] | None = None,
    parent_id: int | None = None,
) -> dict[int, list[str]]:
    """Вложения по задачам; без фильтров — все строки report.attachment."""
    where_parts: list[str] = []
    params: list[Any] = []
    if task_ids is not None:
        where_parts.append("work_package_id = ANY(%s)")
        params.append(list(task_ids))
    if parent_id is not None:
        where_parts.append(
            "work_package_id IN (SELECT work_package_id FROM report.task WHERE parent_id = %s)"
        )
        params.append(parent_id)
    where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""
    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT work_package_id, filename
            FROM report.attachment
            {where_sql}
            ORDER BY work_package_id, ord
            """,
            params,
        )
        grouped: dict[int, list[str]] = {}
        for wp_id, filename in cur.fetchall():
            grouped.setdefault(int(wp_id), []).append(filename)
    return grouped


def _float_or_none(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


def _row_to_task(row: tuple, attachments: dict[int, list[str]]) -> dict[str, Any]:
    wp_id = int(row[0])
    created_at = row[19]
    created_ts = format_created_ts_iso(created_at)
    return {
        "id": wp_id,
        "project": row[1],
        "subject": row[2],
        "type": row[3],
        "status": row[4],
        "priority": row[5],
        "author": row[6],
        "assignee": row[7],
        "developer": row[8],
        "technologist": row[9],
        "tester": row[10],
        "project_team": row[11],
        "parent_id": row[12],
        "parent_subject": row[13],
        "progress": int(row[14] or 0),
        "estimated": _float_or_none(row[15]),
        "spent": _float_or_none(row[16]),
        "start_date": format_ru_date_value(row[17]),
        "due_date": format_ru_date_value(row[18]),
        "created": row[20],
        "updated": row[21],
        "created_ts": created_ts,
        "description": row[22] or "",
        "attachments": attachments.get(wp_id, []),
    }


def load_tasks(conn, *, task_ids: set[int] | None = None) -> list[dict[str, Any]]:
    """Задачи отчёта из report.task (+ вложения из report.attachment)."""
    attachments = _load_attachments_map(conn, task_ids=task_ids)
    where_sql = ""
    params: list[Any] = []
    if task_ids is not None:
        where_sql = "WHERE t.work_package_id = ANY(%s)"
        params.append(list(task_ids))
    with conn.cursor() as cur:
        cur.execute(
            f"""
            {_TASK_SELECT}
            {where_sql}
            ORDER BY t.work_package_id
            """,
            params,
        )
        return [_row_to_task(row, attachments) for row in cur.fetchall()]


def load_structure_tasks(
    conn,
    *,
    task_ids: set[int] | None = None,
) -> list[dict[str, Any]]:
    """Структурные задачи (JOIN nsi.wp_type_rule, in_structure=TRUE)."""
    attachments = _load_attachments_map(conn, task_ids=task_ids)
    where_parts = ["w.in_structure = TRUE"]
    params: list[Any] = []
    if task_ids is not None:
        where_parts.append("t.work_package_id = ANY(%s)")
        params.append(list(task_ids))
    where_sql = "WHERE " + " AND ".join(where_parts)
    with conn.cursor() as cur:
        cur.execute(
            f"""
            {_TASK_SELECT}
            JOIN nsi.wp_type_rule w ON w.type_name = t.type_name
            {where_sql}
            ORDER BY t.work_package_id
            """,
            params,
        )
        return [_row_to_task(row, attachments) for row in cur.fetchall()]


def load_tasks_by_parent_id(conn, parent_id: int) -> list[dict[str, Any]]:
    attachments = _load_attachments_map(conn, parent_id=parent_id)
    with conn.cursor() as cur:
        cur.execute(
            f"""
            {_TASK_SELECT}
            WHERE t.parent_id = %s
            ORDER BY t.work_package_id
            """,
            (parent_id,),
        )
        return [_row_to_task(row, attachments) for row in cur.fetchall()]


def load_task_activities_map(
    conn,
    *,
    task_ids: set[int] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    activity_filter = ""
    line_where = ""
    activity_params: list[Any] = []
    line_params: list[Any] = []
    if task_ids is not None:
        activity_filter = "WHERE work_package_id = ANY(%s)"
        line_where = """
            WHERE activity_id IN (
                SELECT activity_id FROM report.task_activity WHERE work_package_id = ANY(%s)
            )
        """
        activity_params = [list(task_ids)]
        line_params = [list(task_ids)]
    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT
                activity_id,
                work_package_id,
                changed_at,
                changed_at_display,
                user_name,
                comment
            FROM report.task_activity
            {activity_filter}
            ORDER BY work_package_id, changed_at, activity_id
            """,
            activity_params,
        )
        by_wp: dict[str, list[dict[str, Any]]] = {}
        by_id: dict[int, dict[str, Any]] = {}
        for activity_id, wp_id, changed_at, display, user_name, comment in cur.fetchall():
            item = {
                "activity_id": int(activity_id),
                "changed_at": format_iso_z(changed_at),
                "changed_at_display": display or "—",
                "user": user_name or "—",
                "comment": comment or "",
                "lines": [],
            }
            wp_key = str(int(wp_id))
            by_wp.setdefault(wp_key, []).append(item)
            by_id[int(activity_id)] = item
        cur.execute(
            f"""
            SELECT activity_id, field_name, from_value, to_value
            FROM report.activity_line
            {line_where}
            ORDER BY activity_id, ord
            """,
            line_params,
        )
        for activity_id, field_name, from_value, to_value in cur.fetchall():
            activity = by_id.get(int(activity_id))
            if activity is None:
                continue
            activity["lines"].append(
                {
                    "field": field_name or "—",
                    "from": from_value or "—",
                    "to": to_value or "—",
                }
            )
    return by_wp


def load_status_history_map(
    conn,
    *,
    task_ids: set[int] | None = None,
) -> dict[int, list[dict]]:
    where_sql = ""
    params: list[Any] = []
    if task_ids is not None:
        where_sql = "WHERE work_package_id = ANY(%s)"
        params.append(list(task_ids))
    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT
                work_package_id,
                changed_at,
                from_status,
                to_status,
                user_name,
                comment
            FROM report.status_event
            {where_sql}
            ORDER BY work_package_id, changed_at, activity_id
            """,
            params,
        )
        grouped: dict[int, list[dict]] = {}
        for wp_id, changed_at, from_status, to_status, user_name, comment in cur.fetchall():
            display, iso = format_status_event_timestamp(changed_at)
            grouped.setdefault(int(wp_id), []).append(
                {
                    "changed_at": display,
                    "changed_at_iso": iso,
                    "from_status": from_status or "—",
                    "to_status": to_status or "—",
                    "assignee": user_name or "—",
                    "assignee_simultaneous": False,
                    "comment": comment or "",
                }
            )
    return grouped


def load_work_package_raw(conn, task_id: int) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, project_id, loaded_at, payload
            FROM source.work_package
            WHERE id = %s
            """,
            (task_id,),
        )
        row = cur.fetchone()
        if not row:
            raise KeyError(task_id)
        wp_id, project_id, loaded_at, payload = row
        cur.execute(
            """
            SELECT payload FROM source.activity
            WHERE work_package_id = %s
            ORDER BY created_at, id
            """,
            (task_id,),
        )
        activities = [r[0] for r in cur.fetchall() if isinstance(r[0], dict)]
        cur.execute(
            """
            SELECT payload FROM source.relation
            WHERE from_work_package_id = %s OR to_work_package_id = %s
            """,
            (task_id, task_id),
        )
        relations = [r[0] for r in cur.fetchall() if isinstance(r[0], dict)]
    return {
        "id": int(wp_id),
        "project_id": int(project_id),
        "loaded_at": format_iso_z_optional(loaded_at),
        "work_package": payload if isinstance(payload, dict) else {},
        "activities": {"_embedded": {"elements": activities}},
        "relations": {"_embedded": {"elements": relations}},
    }


def build_task_index(tasks: list[dict]) -> dict[int, dict]:
    return {int(task["id"]): task for task in tasks}


def build_ancestor_chain(task: dict, index: dict[int, dict]) -> list[dict]:
    chain: list[dict] = []
    seen: set[int] = set()
    current_id = task.get("parent_id")
    fallback_subject = task.get("parent_subject")
    while current_id is not None and int(current_id) not in seen:
        seen.add(int(current_id))
        parent = index.get(int(current_id))
        if parent:
            chain.append(
                {
                    "id": int(parent["id"]),
                    "type": parent.get("type") or "—",
                    "subject": parent.get("subject") or "—",
                }
            )
            current_id = parent.get("parent_id")
        else:
            chain.append(
                {
                    "id": int(current_id),
                    "type": "—",
                    "subject": fallback_subject if fallback_subject != "—" else "—",
                }
            )
            break
    chain.reverse()
    return chain


def enrich_tasks_with_ancestors(tasks: list[dict], index: dict[int, dict]) -> None:
    for task in tasks:
        task["ancestors"] = build_ancestor_chain(task, index)


def enrich_tasks_with_last_status(tasks: list[dict], grouped: dict[int, list[dict]]) -> None:
    for task in tasks:
        events = grouped.get(int(task["id"]), [])
        if not events:
            task["last_status_changed"] = "—"
            task["last_status_changed_ts"] = None
            continue
        latest = max(events, key=lambda event: event.get("changed_at_iso") or "")
        dt = parse_iso_datetime(latest.get("changed_at_iso"))
        task["last_status_changed"] = latest["changed_at"]
        task["last_status_changed_ts"] = format_iso_z_optional(dt)


def filter_report_tasks(tasks: list[dict]) -> list[dict]:
    return [
        task
        for task in tasks
        if task.get("type") in REPORT_WORK_PACKAGE_TYPES or task.get("type") == TYPE_DEVOPS_REQUEST
    ]


def filter_structure_tasks(tasks: list[dict]) -> list[dict]:
    return [task for task in tasks if task.get("type") in STRUCTURE_TASK_TYPES]


def status_history_for_report(
    history_map: dict[int, list[dict]],
    report_ids: set[int],
    structure_ids: set[int],
) -> dict[str, list[dict]]:
    result: dict[str, list[dict]] = {}
    for task_id, events in history_map.items():
        if task_id in report_ids or task_id in structure_ids:
            result[str(task_id)] = events
    return result


def _resolve_load_ids(
    conn,
    mode: str | None,
    from_dt: datetime | None,
    to_dt: datetime | None,
) -> tuple[set[int], set[int]] | None:
    """period_ids (SQL-фильтр) и expanded_ids (с предками для иерархии)."""
    if not mode or from_dt is None or to_dt is None:
        return None
    period_ids = load_task_ids_in_period(conn, mode, from_dt, to_dt)
    expanded_ids = expand_task_ids_with_ancestors(conn, period_ids)
    return period_ids, expanded_ids


def load_tasks_for_hierarchy(
    conn,
    *,
    mode: str | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
    task_ids: set[int] | None = None,
) -> list[dict[str, Any]]:
    """Задачи для дерева hierarchy без history и без загрузки вложений."""
    if task_ids is None and mode and from_dt and to_dt:
        resolved = _resolve_load_ids(conn, mode, from_dt, to_dt)
        if resolved is not None:
            _, task_ids = resolved
    where_sql = ""
    params: list[Any] = []
    if task_ids is not None:
        where_sql = "WHERE t.work_package_id = ANY(%s)"
        params.append(list(task_ids))
    with conn.cursor() as cur:
        cur.execute(
            f"""
            {_TASK_SELECT}
            {where_sql}
            ORDER BY t.work_package_id
            """,
            params,
        )
        empty_attachments: dict[int, list[str]] = {}
        return [_row_to_task(row, empty_attachments) for row in cur.fetchall()]


def load_enriched_tasks(
    conn,
    *,
    mode: str | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
    task_ids: set[int] | None = None,
) -> dict[str, Any]:
    """Задачи common API: строки + история + enrich для модалок и иерархии."""
    period_ids: set[int] | None = None
    if task_ids is None and mode and from_dt and to_dt:
        resolved = _resolve_load_ids(conn, mode, from_dt, to_dt)
        if resolved is not None:
            period_ids, task_ids = resolved
    elif task_ids is not None:
        task_ids = expand_task_ids_with_ancestors(conn, set(task_ids))

    all_tasks = load_tasks(conn, task_ids=task_ids)
    history_map = load_status_history_map(conn, task_ids=task_ids)
    enrich_tasks_with_last_status(all_tasks, history_map)

    task_index = build_task_index(all_tasks)
    enrich_tasks_with_ancestors(all_tasks, task_index)

    report_tasks = filter_report_tasks(all_tasks)
    if period_ids is not None:
        tasks = [task for task in report_tasks if int(task["id"]) in period_ids]
    else:
        tasks = report_tasks
    structure_tasks = filter_structure_tasks(all_tasks)
    report_ids = {task["id"] for task in tasks}
    structure_ids = {task["id"] for task in structure_tasks}

    enrich_tasks_with_ancestors(tasks, task_index)
    enrich_tasks_with_ancestors(structure_tasks, task_index)

    status_history = status_history_for_report(history_map, report_ids, structure_ids)

    return {
        "all_tasks": all_tasks,
        "tasks": tasks,
        "structure_tasks": structure_tasks,
        "status_history": status_history,
        "history_map": history_map,
        "task_index": task_index,
    }
