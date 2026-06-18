# -*- coding: utf-8 -*-
"""Сборка задач и журнала из OpenProject bundle (ETL → report.*)."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

from etl.load_source.journal_text import (
    parse_field_change_from_html,
    split_from_to_on_na,
    strip_html,
)
from etl.load_source.dates import parse_date

FIELD_MAP = {
    "статус": "status",
    "проект": "project",
    "тип": "type",
    "приоритет": "priority",
    "автор": "author",
    "разработчик": "developer",
    "технолог": "technologist",
    "тестировщик": "tester",
}

# Соответствие кастомных полей OpenProject (HAL _links) ролям в отчёте
CUSTOM_FIELD_DEVELOPER = "customField7"
CUSTOM_FIELD_TECHNOLOGIST = "customField6"
CUSTOM_FIELD_TESTER = "customField13"
CUSTOM_FIELD_PROJECT_TEAM = "customField10"

FILE_ADDED_RE = re.compile(r"^Файл\s+(.+?)\s+добавлено$", re.IGNORECASE)
FILE_REMOVED_RE = re.compile(r"^Файл\s+(.+?)\s+удалено$", re.IGNORECASE)
FILE_ADDED_PAREN_RE = re.compile(r"^Файл\s+добавлен\s+\((.+)\)$", re.IGNORECASE)
DESCRIPTION_SET_RE = re.compile(
    r"^Описание\s+установлена\s+\(?/journals/(\d+)/diff/description\)?$",
    re.IGNORECASE,
)
DESCRIPTION_CHANGED_RE = re.compile(
    r"^Описание\s+изменена\s+\(?/journals/(\d+)/diff/description\)?$",
    re.IGNORECASE,
)


def build_project_name_index(projects: Iterable[Dict[str, Any]]) -> Dict[int, str]:
    names: Dict[int, str] = {}
    for item in projects:
        project_id = item.get("id")
        project = item.get("project") or {}
        name = project.get("name")
        if project_id is not None and name:
            names[int(project_id)] = name
    return names


def parse_generic_field_change(text: str) -> tuple[Optional[str], Optional[str], Optional[str]]:
    if not text:
        return None, None, None

    field_name, from_val, to_val = parse_field_change_from_html(text)
    if field_name:
        key = field_name.lower()
        if key == "прогресс (%)":
            return "progress", from_val, to_val
        return field_name, from_val, to_val

    text = strip_html(text).strip()

    m = re.search(r"^Прогресс\s*\(%\)\s+изменено\s+с\s+(.+?)\s+на\s+(.+)$", text, re.IGNORECASE)
    if m:
        return "progress", m.group(1).strip(), m.group(2).strip()

    m = re.search(r"^(.+?)\s+присвоено\s+значение\s+(.+)$", text, re.IGNORECASE)
    if m:
        return m.group(1).strip(), None, m.group(2).strip()

    m = re.search(r"^(.+?)\s+изменено\s+с\s+(.+)$", text, re.IGNORECASE)
    if m:
        from_val, to_val = split_from_to_on_na(m.group(2))
        if from_val is not None and to_val is not None:
            return m.group(1).strip(), from_val, to_val

    m = re.search(r"^(.+?)\s+изменено:\s+(.+?)\s*->\s*(.+)$", text, re.IGNORECASE)
    if m:
        return m.group(1).strip(), m.group(2).strip(), m.group(3).strip()

    m = re.search(r"^(.+?)\s+изменена\s+с\s+(.+)$", text, re.IGNORECASE)
    if m:
        from_val, to_val = split_from_to_on_na(m.group(2))
        if from_val is not None and to_val is not None:
            return m.group(1).strip(), from_val, to_val

    return None, None, None


def normalize_person(value: Optional[str]) -> str:
    text = (value or "").strip()
    if not text or text.lower() == "не назначен":
        return "—"
    return text


def parse_iso_datetime(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
    except ValueError:
        return None


def format_api_datetime(value: Optional[str]) -> str:
    dt = parse_iso_datetime(value)
    if dt:
        return dt.strftime("%d.%m.%Y %H:%M")
    return "—"


def parse_iso_duration_hours(value: Any) -> Optional[float]:
    if value in (None, ""):
        return None
    text = str(value).strip()
    if not text:
        return None
    if text.replace(".", "", 1).isdigit():
        try:
            return float(text)
        except ValueError:
            return None
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$", text)
    if not m:
        return None
    hours = int(m.group(1) or 0)
    minutes = int(m.group(2) or 0)
    seconds = float(m.group(3) or 0)
    return round(hours + minutes / 60 + seconds / 3600, 2)


def normalize_description(work_package: Dict[str, Any]) -> str:
    description = work_package.get("description") or {}
    if not isinstance(description, dict):
        return ""
    raw = description.get("raw") or description.get("html") or ""
    if not raw:
        return ""
    text = strip_html(str(raw)).strip()
    return text


def parse_attachment_change(raw: str) -> Optional[tuple[str, str]]:
    text = strip_html(raw).strip()
    if not text:
        return None
    for pattern, action in (
        (FILE_ADDED_RE, "added"),
        (FILE_REMOVED_RE, "removed"),
        (FILE_ADDED_PAREN_RE, "added"),
    ):
        match = pattern.match(text)
        if match:
            return action, match.group(1).strip()
    return None


def extract_attachments_from_record(record: Dict[str, Any]) -> List[str]:
    """Текущий список вложений по журналу: добавление/удаление файлов."""
    attachments: List[str] = []
    known: set[str] = set()
    for activity in sorted(
        activity_elements(record),
        key=lambda item: item.get("createdAt") or "",
    ):
        for detail in activity.get("details") or []:
            raw = detail.get("raw") or detail.get("html") or ""
            parsed = parse_attachment_change(raw)
            if not parsed:
                continue
            action, filename = parsed
            if not filename:
                continue
            if action == "added":
                if filename not in known:
                    attachments.append(filename)
                    known.add(filename)
            elif action == "removed" and filename in known:
                attachments.remove(filename)
                known.remove(filename)
    return attachments


def activity_elements(record: Dict[str, Any]) -> List[Dict[str, Any]]:
    activities = record.get("activities") or {}
    return activities.get("_embedded", {}).get("elements", [])


def user_id_from_href(href: Optional[str]) -> Optional[int]:
    if not href:
        return None
    try:
        return int(href.rstrip("/").split("/")[-1])
    except ValueError:
        return None


def build_user_name_index(bundle: Dict[str, Any]) -> Dict[int, str]:
    """Сопоставление /api/v3/users/{id} → ФИО из memberships проектов."""
    names: Dict[int, str] = {}
    for project in bundle.get("projects", []):
        memberships = project.get("memberships") or {}
        for item in memberships.get("_embedded", {}).get("elements", []):
            principal = item.get("_links", {}).get("principal", {})
            user_id = user_id_from_href(principal.get("href"))
            title = principal.get("title")
            if user_id is not None and title:
                names[user_id] = title.strip()
    return names


def resolve_user_name(
    user_link: Optional[Dict[str, Any]],
    user_names: Dict[int, str],
) -> str:
    if not user_link:
        return "—"
    title = user_link.get("title")
    if title:
        return str(title).strip()
    user_id = user_id_from_href(user_link.get("href"))
    if user_id is not None and user_id in user_names:
        return user_names[user_id]
    return "—"


def enrich_status_changes_users(
    changes: List[Dict[str, Any]],
    user_names: Dict[int, str],
) -> None:
    for item in changes:
        if item.get("user_name"):
            continue
        user_id = user_id_from_href(item.get("user_id"))
        if user_id is not None and user_id in user_names:
            item["user_name"] = user_names[user_id]


def parse_activity_detail(raw: str) -> Optional[Dict[str, str]]:
    if not raw:
        return None

    plain = strip_html(raw).strip()
    if not plain:
        return None

    description_match = DESCRIPTION_SET_RE.match(plain) or DESCRIPTION_CHANGED_RE.match(plain)
    if description_match:
        action = "Добавлено" if DESCRIPTION_SET_RE.match(plain) else "Изменено"
        return {
            "field": "Описание",
            "from": "—",
            "to": action,
        }

    field_name, from_val, to_val = parse_generic_field_change(raw)
    if field_name:
        display_field = "Прогресс (%)" if field_name == "progress" else field_name
        return {
            "field": display_field,
            "from": from_val or "—",
            "to": to_val or "—",
        }

    m = re.match(
        r"^(.+?)\s+(?:установлена|изменена|изменено|добавлено|удалено)\b(.*)$",
        plain,
        re.IGNORECASE,
    )
    if m:
        field = m.group(1).strip()
        rest = m.group(2).strip()
        return {
            "field": field,
            "from": "—",
            "to": rest or plain,
        }

    return {"field": "—", "from": "—", "to": plain}


def activity_to_record(
    activity: Dict[str, Any],
    user_names: Dict[int, str],
) -> Dict[str, Any]:
    links = activity.get("_links", {})
    comment = activity.get("comment") or {}
    comment_raw = comment.get("raw", "") if isinstance(comment, dict) else ""
    lines: List[Dict[str, str]] = []
    for detail in activity.get("details") or []:
        text = detail.get("html") or detail.get("raw") or ""
        parsed = parse_activity_detail(text)
        if parsed:
            lines.append(parsed)

    created_at = activity.get("createdAt", "")
    return {
        "activity_id": activity.get("id"),
        "changed_at": created_at,
        "changed_at_display": format_api_datetime(created_at),
        "user": resolve_user_name(links.get("user"), user_names),
        "comment": comment_raw.strip(),
        "lines": lines,
    }


def build_task_activities_from_bundle(bundle: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    """Полная история журнала OpenProject по задачам (все поля activities)."""
    user_names = build_user_name_index(bundle)
    result: Dict[str, List[Dict[str, Any]]] = {}
    for record in bundle.get("work_packages", []):
        work_package_id = record.get("id")
        if work_package_id is None:
            continue
        activities = [
            activity_to_record(activity, user_names)
            for activity in sorted(
                activity_elements(record),
                key=lambda item: item.get("createdAt") or "",
            )
        ]
        activities = [item for item in activities if item["lines"] or item["comment"]]
        result[str(int(work_package_id))] = activities
    return result


def apply_activity_state(record: Dict[str, Any], state: Dict[str, Any]) -> None:
    wp = record.get("work_package") or {}
    if wp.get("subject"):
        state["subject"] = wp["subject"]
    if wp.get("percentageDone") is not None:
        state["progress"] = int(wp["percentageDone"])
    estimated = parse_iso_duration_hours(wp.get("estimatedTime"))
    if estimated is not None:
        state["estimated"] = estimated
    spent = parse_iso_duration_hours(wp.get("spentTime"))
    if spent is not None:
        state["spent"] = spent
    if wp.get("createdAt"):
        state["created"] = format_api_datetime(wp["createdAt"])
        dt = parse_iso_datetime(wp["createdAt"])
        state["created_ts"] = dt.isoformat() if dt else None
    if wp.get("updatedAt"):
        state["updated"] = format_api_datetime(wp["updatedAt"])

    for activity in sorted(activity_elements(record), key=lambda a: a.get("createdAt") or ""):
        for detail in activity.get("details") or []:
            text = detail.get("html") or detail.get("raw") or ""
            field_name, from_val, to_val = parse_generic_field_change(text)
            if not field_name:
                continue

            key = FIELD_MAP.get(field_name.lower())
            if key == "progress":
                try:
                    state["progress"] = int(float(str(to_val).replace(",", ".")))
                except (TypeError, ValueError):
                    pass


def _link_entries(work_package: Dict[str, Any], link_name: str) -> List[Dict[str, Any]]:
    raw = (work_package.get("_links") or {}).get(link_name)
    if not raw:
        return []
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    if isinstance(raw, dict) and (raw.get("href") or raw.get("title")):
        return [raw]
    return []


def _link_title(work_package: Dict[str, Any], link_name: str) -> Optional[str]:
    entries = _link_entries(work_package, link_name)
    if not entries:
        return None
    title = (entries[0].get("title") or "").strip()
    return title or None


def _link_titles_joined(
    work_package: Dict[str, Any],
    link_name: str,
    separator: str = ", ",
) -> Optional[str]:
    titles = [
        (entry.get("title") or "").strip()
        for entry in _link_entries(work_package, link_name)
    ]
    titles = [title for title in titles if title]
    return separator.join(titles) if titles else None


def _link_resource_id(work_package: Dict[str, Any], link_name: str) -> Optional[int]:
    entries = _link_entries(work_package, link_name)
    if not entries:
        return None
    return user_id_from_href(entries[0].get("href"))


def apply_work_package_links_state(work_package: Dict[str, Any], state: Dict[str, Any]) -> None:
    """Актуальные значения из HAL _links work package (ответ API OpenProject)."""
    for link_name, state_key in (
        ("type", "type"),
        ("status", "status"),
        ("priority", "priority"),
        ("project", "project"),
    ):
        title = _link_title(work_package, link_name)
        if title:
            state[state_key] = title

    author = _link_title(work_package, "author")
    if author:
        state["author"] = normalize_person(author)

    assignee = _link_title(work_package, "assignee")
    if assignee:
        state["assignee"] = normalize_person(assignee)

    developer = _link_titles_joined(work_package, CUSTOM_FIELD_DEVELOPER)
    if developer:
        state["developer"] = normalize_person(developer)

    technologist = _link_titles_joined(work_package, CUSTOM_FIELD_TECHNOLOGIST)
    if technologist:
        state["technologist"] = technologist

    tester = _link_titles_joined(work_package, CUSTOM_FIELD_TESTER)
    if tester:
        state["tester"] = tester

    project_team = _link_titles_joined(work_package, CUSTOM_FIELD_PROJECT_TEAM)
    if project_team:
        state["project_team"] = project_team

    parent_subject = _link_title(work_package, "parent")
    parent_id = _link_resource_id(work_package, "parent")
    if parent_subject:
        state["parent_subject"] = parent_subject
    if parent_id is not None:
        state["parent_id"] = parent_id


def task_record_from_bundle(
    record: Dict[str, Any],
    project_names: Dict[int, str],
) -> Dict[str, Any]:
    state: Dict[str, Any] = {
        "status": "—",
        "project": "—",
        "type": "—",
        "priority": "—",
        "author": "—",
        "assignee": "—",
        "developer": "—",
        "technologist": "—",
        "tester": "—",
        "project_team": "—",
        "parent_id": None,
        "parent_subject": "—",
        "progress": 0,
        "estimated": None,
        "spent": None,
        "updated": "—",
        "created": "—",
        "created_ts": None,
        "subject": "—",
    }
    work_package = record.get("work_package") or {}
    apply_work_package_links_state(work_package, state)
    apply_activity_state(record, state)

    project_id = record.get("project_id")
    if state["project"] == "—" and project_id is not None:
        state["project"] = project_names.get(int(project_id), "—")

    description = normalize_description(work_package)
    attachments = extract_attachments_from_record(record)
    start_date = parse_date(work_package.get("startDate"))
    due_date = parse_date(work_package.get("dueDate"))

    return {
        "id": int(record["id"]),
        "project": state["project"],
        "subject": state["subject"],
        "type": state["type"],
        "status": state["status"],
        "priority": state["priority"],
        "author": state["author"],
        "assignee": state["assignee"],
        "developer": state["developer"],
        "technologist": state["technologist"],
        "tester": state["tester"],
        "project_team": state["project_team"],
        "parent_id": state["parent_id"],
        "parent_subject": state["parent_subject"],
        "progress": state["progress"],
        "estimated": state["estimated"],
        "spent": state["spent"],
        "updated": state["updated"],
        "created": state["created"],
        "created_ts": state["created_ts"],
        "start_date": start_date,
        "due_date": due_date,
        "description": description,
        "attachments": attachments,
    }


def build_tasks_from_bundle(bundle: Dict[str, Any]) -> List[Dict[str, Any]]:
    project_names = build_project_name_index(bundle.get("projects", []))
    return [
        task_record_from_bundle(record, project_names)
        for record in bundle.get("work_packages", [])
        if record.get("id") is not None
    ]
