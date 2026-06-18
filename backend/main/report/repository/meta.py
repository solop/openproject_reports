# -*- coding: utf-8 -*-
"""Метаданные выгрузки и счётчики manifest."""

from __future__ import annotations

from typing import Any

from report.domain.dates import format_iso_z_optional


def _latest_load_meta(conn) -> dict[str, Any]:
    """Последняя запись source.load_log."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT meta, exported_at, load_years, load_period_from, load_mode, zip_path, loaded_at
            FROM source.load_log
            ORDER BY id DESC
            LIMIT 1
            """
        )
        row = cur.fetchone()
    if not row:
        return {}
    meta = row[0] or {}
    if not isinstance(meta, dict):
        meta = {}
    meta.setdefault("exported_at", format_iso_z_optional(row[1]))
    meta.setdefault("load_years", row[2])
    meta.setdefault("load_period_from", format_iso_z_optional(row[3]))
    meta.setdefault("load_mode", row[4])
    meta.setdefault("zip_path", row[5])
    meta.setdefault("loaded_at", format_iso_z_optional(row[6]))
    return meta


def load_report_meta(conn) -> dict[str, Any]:
    """Метаданные последней загрузки source."""
    return _latest_load_meta(conn)


def load_manifest_stats(conn) -> dict[str, int]:
    """Счётчики для manifest без загрузки всех задач в память."""
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM report.task")
        total_all = int(cur.fetchone()[0])
        cur.execute(
            """
            SELECT COUNT(*)
            FROM report.task t
            JOIN nsi.wp_type_rule w ON w.type_name = t.type_name AND w.in_report = TRUE
            """
        )
        total_report = int(cur.fetchone()[0])
        cur.execute(
            """
            SELECT COUNT(*)
            FROM report.task t
            JOIN nsi.wp_type_rule w ON w.type_name = t.type_name AND w.in_structure = TRUE
            """
        )
        structure_count = int(cur.fetchone()[0])
        cur.execute(
            """
            SELECT COUNT(*)
            FROM report.task t
            LEFT JOIN nsi.wp_type_rule w ON w.type_name = t.type_name
            WHERE t.parent_id IS NULL
              AND COALESCE(w.parent_optional, FALSE) = FALSE
            """
        )
        violations_missing_parent = int(cur.fetchone()[0])
        cur.execute(
            """
            SELECT COUNT(*)
            FROM report.task t
            JOIN nsi.wp_type_rule w ON w.type_name = t.type_name AND w.in_report = TRUE
            WHERE NOT EXISTS (
                SELECT 1
                FROM report.status_event e
                WHERE e.work_package_id = t.work_package_id
            )
            """
        )
        without_history = int(cur.fetchone()[0])
        cur.execute(
            """
            SELECT COUNT(DISTINCT e.work_package_id)
            FROM report.status_event e
            JOIN report.task t ON t.work_package_id = e.work_package_id
            JOIN nsi.wp_type_rule w ON w.type_name = t.type_name
            WHERE w.in_report = TRUE OR w.in_structure = TRUE
            """
        )
        status_history_tasks = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM report.status_event")
        status_change_events = int(cur.fetchone()[0])
    return {
        "total_tasks_report": total_report,
        "total_tasks_all": total_all,
        "violations_missing_parent": violations_missing_parent,
        "status_history_tasks": status_history_tasks,
        "status_change_events": status_change_events,
        "tasks_without_status_history": without_history,
        "structure_tasks_count": structure_count,
    }
