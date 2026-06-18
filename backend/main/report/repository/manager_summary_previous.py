# -*- coding: utf-8 -*-
"""Сравнение недельного отчёта с метриками на дату в прошлом."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

from report.domain.dates import format_ru_date, naive_local_datetime, parse_iso_datetime
from report.repository.regressions import fetch_combined_regression_summary
from report.rules import ReportRules, TYPE_FUNCTIONAL_TASK

# Поля журнала activity, влияющие на replay состояния задачи на as_of
ACTIVITY_FIELDS = frozenset({"Разработчик", "Технолог", "Тестировщик", "Родитель", "Тип"})

# Ключи счётчиков в summary_previous (без регрессий — они добавляются отдельно)
SUMMARY_COUNT_KEYS = (
    "no_developer",
    "no_technologist",
    "no_tester",
    "debt_blocked",
    "violations_hierarchy",
)

SUMMARY_ID_KEYS = tuple(f"{key}_ids" for key in SUMMARY_COUNT_KEYS)


def _is_empty_role(value: str | None) -> bool:
    return not value or value.strip() in ("", "—")


def _load_tasks_before(conn, as_of: datetime) -> list[dict[str, Any]]:
    """Задачи, уже существовавшие на момент as_of (created_at <= as_of)."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                work_package_id,
                type_name,
                status_name,
                developer_name,
                technologist_name,
                tester_name,
                parent_id,
                project_name,
                project_team,
                created_at
            FROM report.task
            WHERE created_at <= %s
            ORDER BY work_package_id
            """,
            (as_of,),
        )
        rows = cur.fetchall()
    return [
        {
            "id": int(wp_id),
            "type": type_name or "—",
            "status": status_name or "—",
            "developer": developer_name or "—",
            "technologist": technologist_name or "—",
            "tester": tester_name or "—",
            "parent_id": int(parent_id) if parent_id is not None else None,
            "project": project_name or "—",
            "project_team": project_team or "—",
            "created_at": naive_local_datetime(created_at),
        }
        for wp_id, type_name, status_name, developer_name, technologist_name, tester_name, parent_id, project_name, project_team, created_at in rows
    ]


def _load_status_changes_after(conn, as_of: datetime) -> dict[int, list[tuple[datetime, str, str]]]:
    """Смены статуса после as_of — для отката текущего status к значению на as_of."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT work_package_id, changed_at, from_status, to_status
            FROM report.status_event
            WHERE changed_at > %s
            ORDER BY work_package_id, changed_at DESC, activity_id DESC
            """,
            (as_of,),
        )
        rows = cur.fetchall()
    grouped: dict[int, list[tuple[datetime, str, str]]] = defaultdict(list)
    for wp_id, changed_at, from_status, to_status in rows:
        grouped[int(wp_id)].append((changed_at, from_status or "—", to_status or "—"))
    return grouped


def _load_activity_changes_after(
    conn,
    as_of: datetime,
) -> dict[int, dict[str, list[tuple[datetime, str, str]]]]:
    """Изменения ролей/типа/родителя после as_of — для replay полей задачи."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT ta.work_package_id, ta.changed_at, al.field_name, al.from_value, al.to_value
            FROM report.task_activity ta
            JOIN report.activity_line al ON al.activity_id = ta.activity_id
            WHERE al.field_name = ANY(%s)
              AND ta.changed_at > %s
            ORDER BY ta.work_package_id, ta.changed_at DESC, ta.activity_id DESC, al.ord DESC
            """,
            (list(ACTIVITY_FIELDS), as_of),
        )
        rows = cur.fetchall()
    grouped: dict[int, dict[str, list[tuple[datetime, str, str]]]] = defaultdict(
        lambda: defaultdict(list),
    )
    for wp_id, changed_at, field_name, from_value, to_value in rows:
        if field_name not in ACTIVITY_FIELDS:
            continue
        grouped[int(wp_id)][field_name].append(
            (changed_at, from_value or "—", to_value or "—"),
        )
    return grouped


def _value_at_as_of(
    current: str,
    changes: list[tuple[datetime, str, str]],
    as_of: datetime,
) -> str:
    """Значение поля на as_of: откат по from_value событий строго после as_of."""
    value = current or "—"
    for changed_at, from_value, _to_value in changes:
        ts = naive_local_datetime(changed_at)
        if ts is None or ts <= as_of:
            break
        value = from_value or "—"
    return value


def _has_parent_at_as_of(
    current_parent_id: int | None,
    changes: list[tuple[datetime, str, str]],
    as_of: datetime,
) -> bool:
    """Был ли родитель на as_of по журналу поля «Родитель»."""
    has_parent = current_parent_id is not None
    for changed_at, from_value, to_value in changes:
        ts = naive_local_datetime(changed_at)
        if ts is None or ts <= as_of:
            break
        from_empty = _is_empty_role(from_value)
        to_empty = _is_empty_role(to_value)
        if not to_empty and from_empty:
            has_parent = False
        elif to_empty and not from_empty:
            has_parent = True
    return has_parent


def compute_manager_summary_counts_at(
    conn,
    rules: ReportRules,
    as_of: datetime,
) -> dict[str, Any]:
    """Метрики карточек на дату as_of (только события после as_of для replay)."""
    as_of = naive_local_datetime(as_of) or as_of
    min_created = naive_local_datetime(rules.metrics_min_created) or rules.metrics_min_created  # нижняя граница учёта ролей
    tasks = _load_tasks_before(conn, as_of)
    status_map = _load_status_changes_after(conn, as_of)
    activity_map = _load_activity_changes_after(conn, as_of)
    parent_optional = set(rules.parent_optional_types)  # типы без обязательного parent

    counts = {key: 0 for key in SUMMARY_COUNT_KEYS}
    ids: dict[str, list[int]] = {key: [] for key in SUMMARY_ID_KEYS}

    for task in tasks:
        task_id = int(task["id"])
        status_changes = status_map.get(task_id, [])
        activity_changes = activity_map.get(task_id, {})

        status = _value_at_as_of(task["status"], status_changes, as_of)
        developer = _value_at_as_of(
            task["developer"],
            activity_changes.get("Разработчик", []),
            as_of,
        )
        technologist = _value_at_as_of(
            task["technologist"],
            activity_changes.get("Технолог", []),
            as_of,
        )
        tester = _value_at_as_of(
            task["tester"],
            activity_changes.get("Тестировщик", []),
            as_of,
        )
        type_name = _value_at_as_of(
            task["type"],
            activity_changes.get("Тип", []),
            as_of,
        )
        has_parent = _has_parent_at_as_of(
            task["parent_id"],
            activity_changes.get("Родитель", []),
            as_of,
        )

        if status in rules.debt_blocked_statuses:
            counts["debt_blocked"] += 1
            ids["debt_blocked_ids"].append(task_id)

        if not has_parent and type_name not in parent_optional:
            counts["violations_hierarchy"] += 1
            ids["violations_hierarchy_ids"].append(task_id)

        in_metrics_scope = task["created_at"] is not None and task["created_at"] >= min_created
        if not in_metrics_scope:
            continue

        if (
            _is_empty_role(developer)
            and status in rules.no_dev_statuses
            and type_name != TYPE_FUNCTIONAL_TASK
        ):
            counts["no_developer"] += 1
            ids["no_developer_ids"].append(task_id)

        if (
            _is_empty_role(technologist)
            and status in rules.no_tech_statuses
            and task["project"] not in rules.no_tech_excluded_projects
            and task["project_team"] not in rules.no_tech_excluded_project_teams
        ):
            counts["no_technologist"] += 1
            ids["no_technologist_ids"].append(task_id)

        if _is_empty_role(tester) and status in rules.no_test_statuses:
            counts["no_tester"] += 1
            ids["no_tester_ids"].append(task_id)

    result: dict[str, Any] = dict(counts)
    for key, task_ids in ids.items():
        sorted_ids = sorted(task_ids)
        result[key] = sorted_ids
        count_key = key[: -len("_ids")]
        result[count_key] = len(sorted_ids)
    return result


def attach_week_summary_previous(
    conn,
    week_report: dict[str, Any],
    rules: ReportRules,
    ref: datetime,
    *,
    days_back: int = 7,
) -> None:
    """Добавляет в недельный отчёт сравнение с метриками неделю назад."""
    as_of = naive_local_datetime(ref) or ref
    as_of = as_of - timedelta(days=days_back)  # дата среза для baseline карточек
    previous = compute_manager_summary_counts_at(conn, rules, as_of)

    from_dt = parse_iso_datetime(week_report.get("period", {}).get("from"))
    to_dt = parse_iso_datetime(week_report.get("period", {}).get("to"))
    if from_dt is not None and to_dt is not None:
        prev_regressions = fetch_combined_regression_summary(
            conn,
            from_dt=from_dt - timedelta(days=days_back),
            to_dt=to_dt - timedelta(days=days_back),
        )
        previous["regressions"] = prev_regressions["regressions"]
        previous["regressions_ids"] = prev_regressions["regressions_ids"]

    week_report["summary_previous"] = previous  # baseline для стрелок ↑↓ в карточках
    week_report["summary_previous_date"] = format_ru_date(as_of)
    week_report["summary_previous_scope"] = "week"


def attach_month_summary_previous(
    conn,
    month_report: dict[str, Any],
    rules: ReportRules,
) -> None:
    """Добавляет сравнение с метриками на начало календарного месяца."""
    from_dt = parse_iso_datetime(month_report.get("period", {}).get("from"))
    if from_dt is None:
        return
    as_of = naive_local_datetime(from_dt) or from_dt
    previous = compute_manager_summary_counts_at(conn, rules, as_of)
    previous["regressions"] = 0
    previous["regressions_ids"] = []
    month_report["summary_previous"] = previous
    month_report["summary_previous_date"] = format_ru_date(as_of)
    month_report["summary_previous_scope"] = "month"
