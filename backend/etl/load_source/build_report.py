# -*- coding: utf-8 -*-
"""Построение report.* из bundle OpenProject (ETL)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from db.pg import execute_batch
from etl.load_source.activity_parser import build_status_changes_from_activities
from etl.load_source.task_builder import (
    activity_elements,
    build_task_activities_from_bundle,
    build_tasks_from_bundle,
    build_user_name_index,
    enrich_status_changes_users,
    user_id_from_href,
)

def build_status_changes_from_bundle(bundle: dict[str, Any]) -> list[dict]:
    """События смены статуса по всем work packages в zip-bundle."""
    user_names = build_user_name_index(bundle)
    changes: list[dict] = []
    for record in bundle.get("work_packages", []):
        work_package_id = record.get("id")
        if work_package_id is None:
            continue
        changes.extend(
            build_status_changes_from_activities(
                int(work_package_id),
                activity_elements(record),
            )
        )
    enrich_status_changes_users(changes, user_names)
    changes.sort(key=lambda item: (item.get("changed_at") or "", item.get("work_package_id") or 0))
    return changes


def _parse_changed_at(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _status_event_rows(bundle: dict[str, Any]) -> list[tuple[Any, ...]]:
    changes = build_status_changes_from_bundle(bundle)
    rows: list[tuple[Any, ...]] = []
    for item in changes:
        activity_id = item.get("activity_id")
        wp_id = item.get("work_package_id")
        if activity_id is None or wp_id is None:
            continue
        changed_at = _parse_changed_at(item.get("changed_at"))
        if changed_at is None:
            continue
        rows.append(
            (
                int(activity_id),
                int(wp_id),
                changed_at,
                user_id_from_href(item.get("user_id")),
                item.get("user_name"),
                item.get("from_status"),
                item.get("to_status"),
                item.get("change_type") or "status",
                item.get("comment") or "",
            )
        )
    return rows


def rebuild_status_events(
    conn,
    bundle: dict[str, Any],
    *,
    replace: bool,
    wp_ids: set[int],
) -> dict[str, int]:
    """Пересобирает report.status_event после загрузки source."""
    rows = _status_event_rows(bundle)
    with conn.cursor() as cur:
        if replace:
            cur.execute("TRUNCATE report.status_event")
        elif wp_ids:
            cur.execute(
                "DELETE FROM report.status_event WHERE work_package_id = ANY(%s)",
                (list(wp_ids),),
            )
        if rows:
            execute_batch(
                cur,
                """
                INSERT INTO report.status_event (
                    activity_id,
                    work_package_id,
                    changed_at,
                    user_id,
                    user_name,
                    from_status,
                    to_status,
                    change_type,
                    comment
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (activity_id) DO UPDATE SET
                    work_package_id = EXCLUDED.work_package_id,
                    changed_at = EXCLUDED.changed_at,
                    user_id = EXCLUDED.user_id,
                    user_name = EXCLUDED.user_name,
                    from_status = EXCLUDED.from_status,
                    to_status = EXCLUDED.to_status,
                    change_type = EXCLUDED.change_type,
                    comment = EXCLUDED.comment,
                    built_at = NOW()
                """,
                rows,
                page_size=500,
            )
        cur.execute("SELECT COUNT(*) FROM report.status_event")
        total = int(cur.fetchone()[0])
    return {"status_events_inserted": len(rows), "status_events_total": total}


def _parse_iso_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _project_id_by_wp(bundle: dict[str, Any]) -> dict[int, int]:
    mapping: dict[int, int] = {}
    for record in bundle.get("work_packages", []):
        wp_id = record.get("id")
        project_id = record.get("project_id")
        if wp_id is not None and project_id is not None:
            mapping[int(wp_id)] = int(project_id)
    return mapping


def _fetch_source_wp_ids(conn) -> set[int]:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM source.work_package")
        return {int(row[0]) for row in cur.fetchall()}


def _task_and_attachment_rows(
    bundle: dict[str, Any],
    known_wp_ids: set[int] | None = None,
) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]]]:
    project_ids = _project_id_by_wp(bundle)
    loaded_wp_ids = set(project_ids)
    if known_wp_ids:
        loaded_wp_ids |= known_wp_ids
    task_rows: list[tuple[Any, ...]] = []
    attachment_rows: list[tuple[Any, ...]] = []
    for task in build_tasks_from_bundle(bundle):
        wp_id = int(task["id"])
        project_id = project_ids.get(wp_id)
        if project_id is None:
            continue
        parent_id = task.get("parent_id")
        if parent_id is not None and int(parent_id) not in loaded_wp_ids:
            parent_id = None
        created_at = _parse_iso_ts(task.get("created_ts"))
        updated_at = None
        task_rows.append(
            (
                wp_id,
                project_id,
                task.get("project") or "—",
                task.get("subject") or "—",
                task.get("type") or "—",
                task.get("status") or "—",
                task.get("priority") or "—",
                task.get("author") or "—",
                task.get("assignee") or "—",
                task.get("developer") or "—",
                task.get("technologist") or "—",
                task.get("tester") or "—",
                task.get("project_team") or "—",
                parent_id,
                task.get("parent_subject") or "—",
                int(task.get("progress") or 0),
                task.get("estimated"),
                task.get("spent"),
                task.get("start_date"),
                task.get("due_date"),
                created_at,
                updated_at,
                task.get("created") or "—",
                task.get("updated") or "—",
                task.get("description") or "",
            )
        )
        for ord_idx, filename in enumerate(task.get("attachments") or []):
            name = str(filename).strip()
            if name:
                attachment_rows.append((wp_id, ord_idx, name))
    return task_rows, attachment_rows


def rebuild_tasks(
    conn,
    bundle: dict[str, Any],
    *,
    replace: bool,
    wp_ids: set[int],
) -> dict[str, int]:
    """Пересобирает report.task и report.attachment после загрузки source."""
    known_wp_ids = None if replace else _fetch_source_wp_ids(conn)
    task_rows, attachment_rows = _task_and_attachment_rows(
        bundle,
        known_wp_ids=known_wp_ids,
    )
    with conn.cursor() as cur:
        if replace:
            cur.execute("TRUNCATE report.attachment")
            cur.execute("TRUNCATE report.task")
        elif wp_ids:
            wp_list = list(wp_ids)
            cur.execute(
                "DELETE FROM report.attachment WHERE work_package_id = ANY(%s)",
                (wp_list,),
            )
            cur.execute(
                "DELETE FROM report.task WHERE work_package_id = ANY(%s)",
                (wp_list,),
            )
        if task_rows:
            execute_batch(
                cur,
                """
                INSERT INTO report.task (
                    work_package_id,
                    project_id,
                    project_name,
                    subject,
                    type_name,
                    status_name,
                    priority_name,
                    author_name,
                    assignee_name,
                    developer_name,
                    technologist_name,
                    tester_name,
                    project_team,
                    parent_id,
                    parent_subject,
                    progress,
                    estimated_hours,
                    spent_hours,
                    start_date,
                    due_date,
                    created_at,
                    updated_at,
                    created_display,
                    updated_display,
                    description
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                ON CONFLICT (work_package_id) DO UPDATE SET
                    project_id = EXCLUDED.project_id,
                    project_name = EXCLUDED.project_name,
                    subject = EXCLUDED.subject,
                    type_name = EXCLUDED.type_name,
                    status_name = EXCLUDED.status_name,
                    priority_name = EXCLUDED.priority_name,
                    author_name = EXCLUDED.author_name,
                    assignee_name = EXCLUDED.assignee_name,
                    developer_name = EXCLUDED.developer_name,
                    technologist_name = EXCLUDED.technologist_name,
                    tester_name = EXCLUDED.tester_name,
                    project_team = EXCLUDED.project_team,
                    parent_id = EXCLUDED.parent_id,
                    parent_subject = EXCLUDED.parent_subject,
                    progress = EXCLUDED.progress,
                    estimated_hours = EXCLUDED.estimated_hours,
                    spent_hours = EXCLUDED.spent_hours,
                    start_date = EXCLUDED.start_date,
                    due_date = EXCLUDED.due_date,
                    created_at = EXCLUDED.created_at,
                    updated_at = EXCLUDED.updated_at,
                    created_display = EXCLUDED.created_display,
                    updated_display = EXCLUDED.updated_display,
                    description = EXCLUDED.description,
                    built_at = NOW()
                """,
                task_rows,
                page_size=500,
            )
        if attachment_rows:
            execute_batch(
                cur,
                """
                INSERT INTO report.attachment (work_package_id, ord, filename)
                VALUES (%s, %s, %s)
                ON CONFLICT (work_package_id, ord) DO UPDATE SET
                    filename = EXCLUDED.filename
                """,
                attachment_rows,
                page_size=500,
            )
        cur.execute("SELECT COUNT(*) FROM report.task")
        tasks_total = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM report.attachment")
        attachments_total = int(cur.fetchone()[0])
    return {
        "tasks_inserted": len(task_rows),
        "tasks_total": tasks_total,
        "attachments_inserted": len(attachment_rows),
        "attachments_total": attachments_total,
    }


def _task_activity_rows(
    bundle: dict[str, Any],
) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]]]:
    activity_rows: list[tuple[Any, ...]] = []
    line_rows: list[tuple[Any, ...]] = []
    for wp_key, activities in build_task_activities_from_bundle(bundle).items():
        wp_id = int(wp_key)
        for activity in activities:
            activity_id = activity.get("activity_id")
            if activity_id is None:
                continue
            changed_at = _parse_iso_ts(activity.get("changed_at"))
            if changed_at is None:
                continue
            activity_rows.append(
                (
                    int(activity_id),
                    wp_id,
                    changed_at,
                    activity.get("changed_at_display") or "—",
                    activity.get("user") or "—",
                    activity.get("comment") or "",
                )
            )
            for ord_idx, line in enumerate(activity.get("lines") or []):
                line_rows.append(
                    (
                        int(activity_id),
                        ord_idx,
                        line.get("field") or "—",
                        line.get("from") or "—",
                        line.get("to") or "—",
                    )
                )
    return activity_rows, line_rows


def rebuild_task_activities(
    conn,
    bundle: dict[str, Any],
    *,
    replace: bool,
    wp_ids: set[int],
) -> dict[str, int]:
    """Пересобирает report.task_activity и report.activity_line."""
    activity_rows, line_rows = _task_activity_rows(bundle)
    with conn.cursor() as cur:
        if replace:
            cur.execute("TRUNCATE report.task_activity CASCADE")
        elif wp_ids:
            cur.execute(
                "DELETE FROM report.task_activity WHERE work_package_id = ANY(%s)",
                (list(wp_ids),),
            )
        if activity_rows:
            execute_batch(
                cur,
                """
                INSERT INTO report.task_activity (
                    activity_id,
                    work_package_id,
                    changed_at,
                    changed_at_display,
                    user_name,
                    comment
                ) VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (activity_id) DO UPDATE SET
                    work_package_id = EXCLUDED.work_package_id,
                    changed_at = EXCLUDED.changed_at,
                    changed_at_display = EXCLUDED.changed_at_display,
                    user_name = EXCLUDED.user_name,
                    comment = EXCLUDED.comment,
                    built_at = NOW()
                """,
                activity_rows,
                page_size=500,
            )
        if line_rows:
            execute_batch(
                cur,
                """
                INSERT INTO report.activity_line (
                    activity_id, ord, field_name, from_value, to_value
                ) VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (activity_id, ord) DO UPDATE SET
                    field_name = EXCLUDED.field_name,
                    from_value = EXCLUDED.from_value,
                    to_value = EXCLUDED.to_value
                """,
                line_rows,
                page_size=500,
            )
        cur.execute("SELECT COUNT(*) FROM report.task_activity")
        activities_total = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM report.activity_line")
        lines_total = int(cur.fetchone()[0])
    return {
        "task_activities_inserted": len(activity_rows),
        "task_activities_total": activities_total,
        "activity_lines_inserted": len(line_rows),
        "activity_lines_total": lines_total,
    }


def rebuild_report_tables(
    conn,
    bundle: dict[str, Any],
    *,
    replace: bool,
    wp_ids: set[int],
) -> dict[str, int]:
    """Пересобирает все материализованные таблицы report."""
    stats: dict[str, int] = {}
    stats.update(rebuild_status_events(conn, bundle, replace=replace, wp_ids=wp_ids))
    stats.update(rebuild_tasks(conn, bundle, replace=replace, wp_ids=wp_ids))
    stats.update(rebuild_task_activities(conn, bundle, replace=replace, wp_ids=wp_ids))
    return stats
