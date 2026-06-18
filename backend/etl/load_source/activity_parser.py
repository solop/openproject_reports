# -*- coding: utf-8 -*-
"""Парсинг activities OpenProject → события смены статуса (ETL → report.status_event)."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Optional

from etl.load_source.journal_text import (
    parse_field_change_from_html,
    split_from_to_on_na,
    strip_html,
)

ASSIGNEE_FIELD_PATTERN = r"(?:[Ии]сполнитель|[Нн]азначенный|[Тт]ехнолог)"


def parse_change_from_text(text: str) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Возвращает: (change_type, from_value, to_value)
    change_type: 'status' | 'assignee' | None
    """
    if not text:
        return None, None, None

    field_name, from_val, to_val = parse_field_change_from_html(text)
    if field_name:
        if field_name.lower() == "статус":
            return "status", from_val, to_val
        if re.fullmatch(ASSIGNEE_FIELD_PATTERN, field_name, re.IGNORECASE):
            return "assignee", from_val, to_val

    text = strip_html(text).strip()

    m = re.search(r"^[Сс]татус\s+присвоено\s+значение\s+(.+)$", text, re.IGNORECASE)
    if m:
        return "status", None, m.group(1).strip()

    m = re.search(r"^[Сс]татус\s+измен[её]н[оа]?\s+с\s+(.+)$", text, re.IGNORECASE)
    if m:
        from_val, to_val = split_from_to_on_na(m.group(1))
        if from_val is not None and to_val is not None:
            return "status", from_val, to_val

    m = re.search(r"^[Сс]татус\s+измен[её]н[оа]?:\s+(.+?)\s*->\s*(.+)$", text, re.IGNORECASE)
    if m:
        return "status", m.group(1).strip(), m.group(2).strip()

    m = re.search(
        rf"^{ASSIGNEE_FIELD_PATTERN}\s+присвоено\s+значение\s+(.+)$",
        text,
        re.IGNORECASE,
    )
    if m:
        return "assignee", None, m.group(1).strip()

    m = re.search(
        rf"^{ASSIGNEE_FIELD_PATTERN}\s+измен[её]н[оа]?\s+с\s+(.+)$",
        text,
        re.IGNORECASE,
    )
    if m:
        from_val, to_val = split_from_to_on_na(m.group(1))
        if from_val is not None and to_val is not None:
            return "assignee", from_val, to_val

    m = re.search(
        rf"^{ASSIGNEE_FIELD_PATTERN}\s+измен[её]н[оа]?:\s+(.+?)\s*->\s*(.+)$",
        text,
        re.IGNORECASE,
    )
    if m:
        return "assignee", m.group(1).strip(), m.group(2).strip()

    return None, None, None


def extract_change_texts(activity: dict[str, Any]) -> list[str]:
    """Собирает текстовые фрагменты из title и details (raw/html) одной activity."""
    texts: list[str] = []

    title = activity.get("_links", {}).get("self", {}).get("title", "")
    if title:
        texts.append(title)

    details = activity.get("details", [])
    if isinstance(details, dict):
        details = [details]

    for detail in details or []:
        if not isinstance(detail, dict):
            continue
        for key in ("raw", "html"):
            value = detail.get(key, "")
            if value:
                texts.append(value)

    return texts


def parse_activity_changes(activity: dict[str, Any]) -> tuple[Optional[tuple], Optional[tuple]]:
    """Из одной activity извлекает смену статуса и исполнителя, если есть."""
    status_change = None
    assignee_change = None

    for text in extract_change_texts(activity):
        change_type, from_val, to_val = parse_change_from_text(text)
        if change_type == "status":
            status_change = (from_val, to_val)
        elif change_type == "assignee":
            assignee_change = (from_val, to_val)

    return status_change, assignee_change


def group_activities_by_time(activities: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Группирует activities по createdAt (одинаковая метка — одно событие в UI OpenProject)."""
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for activity in activities:
        created_at = activity.get("createdAt", "")
        if created_at:
            groups[created_at].append(activity)

    return groups


def build_status_changes_from_activities(
    work_package_id: int,
    activities: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Из списка activities одной задачи извлекает события смены статуса."""
    changes: list[dict[str, Any]] = []
    activity_groups = group_activities_by_time(activities)
    current_assignee: Optional[str] = None

    for changed_at in sorted(activity_groups.keys()):
        group = activity_groups[changed_at]

        status_change = None
        assignee_change = None

        for activity in group:
            parsed_status, parsed_assignee = parse_activity_changes(activity)
            links = activity.get("_links", {})

            if parsed_status:
                from_status, to_status = parsed_status
                status_change = {
                    "activity": activity,
                    "from_status": from_status,
                    "to_status": to_status,
                    "links": links,
                }

            if parsed_assignee:
                from_assignee, to_assignee = parsed_assignee
                assignee_change = {
                    "from_assignee": from_assignee,
                    "to_assignee": to_assignee,
                }
                current_assignee = to_assignee

        if not status_change:
            continue

        assignee_at_moment = current_assignee
        assignee_changed_simultaneously = assignee_change is not None

        if assignee_change:
            if assignee_change["to_assignee"] != "Не назначен":
                assignee_at_moment = assignee_change["to_assignee"]
            else:
                assignee_at_moment = None

        activity = status_change["activity"]
        links = status_change["links"]
        comment = activity.get("comment") or {}

        changes.append(
            {
                "work_package_id": work_package_id,
                "activity_id": activity.get("id"),
                "changed_at": changed_at,
                "user_id": links.get("user", {}).get("href"),
                "user_name": links.get("user", {}).get("title"),
                "change_type": "status",
                "from_status": status_change["from_status"],
                "to_status": status_change["to_status"],
                "assignee_at_moment": assignee_at_moment,
                "assignee_changed_simultaneously": assignee_changed_simultaneously,
                "comment": comment.get("raw", "") if isinstance(comment, dict) else "",
            }
        )

    return changes
