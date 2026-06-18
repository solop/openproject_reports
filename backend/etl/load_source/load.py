# -*- coding: utf-8 -*-
"""Загрузка load_open_project_py.zip в схему source (полная или инкремент по состоянию БД)."""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable, Iterator, Optional

_BACKEND = Path(__file__).resolve().parent.parent.parent
_MAIN = _BACKEND / "main"
for _path in (_BACKEND, _MAIN):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from db.config import database_url, default_zip_path
from db.pg import connect, execute_batch, jsonb
from etl.load_source.bundle import load_bundle_from_zip
from etl.load_source.nsi.sync import sync_refs
from etl.load_source.build_report import rebuild_report_tables
from etl.load_source.dates import parse_date, parse_ts
from etl.load_source.task_builder import user_id_from_href

BATCH_SIZE = 500
APPEND_OVERLAP_HOURS = 1

DATA_LINK_NAMES = frozenset({
    "type",
    "status",
    "priority",
    "project",
    "category",
    "version",
    "author",
    "assignee",
    "responsible",
    "parent",
    "budget",
})

HREF_RESOURCE_RE = re.compile(r"/api/v3/(\w+)/(\d+)")

SOURCE_DATA_TABLES = (
    "relation",
    "activity_detail",
    "activity",
    "work_package_link",
    "work_package",
    "membership",
    "project",
)


def is_data_link(link_name: str) -> bool:
    if link_name == "customFields":
        return False
    if link_name.startswith("customField"):
        return True
    return link_name in DATA_LINK_NAMES


def parse_resource(href: Optional[str]) -> tuple[Optional[str], Optional[int]]:
    if not href:
        return None, None
    match = HREF_RESOURCE_RE.search(href)
    if not match:
        return None, None
    return match.group(1), int(match.group(2))


def link_entries(work_package: dict[str, Any], link_name: str) -> list[dict[str, Any]]:
    raw = (work_package.get("_links") or {}).get(link_name)
    if not raw:
        return []
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    if isinstance(raw, dict) and (raw.get("href") or raw.get("title")):
        return [raw]
    return []


def parent_id_from_links(work_package: dict[str, Any]) -> Optional[int]:
    entries = link_entries(work_package, "parent")
    if not entries:
        return None
    return user_id_from_href(entries[0].get("href"))


def scalar_custom_fields(work_package: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in work_package.items():
        if not key.startswith("customField"):
            continue
        if isinstance(value, (dict, list)):
            continue
        result[key] = value
    return result


def activity_elements(record: dict[str, Any]) -> list[dict[str, Any]]:
    activities = record.get("activities") or {}
    return activities.get("_embedded", {}).get("elements", []) or []


def relation_elements(record: dict[str, Any]) -> list[dict[str, Any]]:
    relations = record.get("relations") or {}
    return relations.get("_embedded", {}).get("elements", []) or []


def membership_elements(project_record: dict[str, Any]) -> list[dict[str, Any]]:
    memberships = project_record.get("memberships") or {}
    return memberships.get("_embedded", {}).get("elements", []) or []


def source_has_data(conn) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT EXISTS (SELECT 1 FROM source.work_package LIMIT 1)")
        return bool(cur.fetchone()[0])


def resolve_db_load_mode(conn) -> str:
    return "incremental" if source_has_data(conn) else "full"


def fetch_wp_updated_at_map(conn) -> dict[int, datetime]:
    with conn.cursor() as cur:
        cur.execute("SELECT id, updated_at FROM source.work_package")
        result: dict[int, datetime] = {}
        for wp_id, updated_at in cur.fetchall():
            if wp_id is not None and updated_at is not None:
                result[int(wp_id)] = updated_at
        return result


def fetch_existing_wp_ids(conn) -> set[int]:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM source.work_package")
        return {int(row[0]) for row in cur.fetchall()}


def zip_work_package_ids(bundle: dict[str, Any]) -> set[int]:
    return {
        int(record["id"])
        for record in (bundle.get("work_packages") or [])
        if record.get("id") is not None
    }


def resolve_deleted_wp_ids(
    conn,
    bundle: dict[str, Any],
) -> list[int]:
    """Id для удаления из БД: meta.reconcile + расхождение zip vs source."""
    meta = bundle.get("meta") or {}
    from_meta = {
        int(wp_id)
        for wp_id in (meta.get("reconcile") or {}).get("deleted_wp_ids") or []
        if wp_id is not None
    }
    zip_ids = zip_work_package_ids(bundle)
    from_diff = fetch_existing_wp_ids(conn) - zip_ids if source_has_data(conn) else set()
    return sorted(from_meta | from_diff)


def delete_work_packages_by_ids(conn, wp_ids: list[int]) -> int:
    if not wp_ids:
        return 0
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM source.work_package WHERE id = ANY(%s)",
            (wp_ids,),
        )
        return int(cur.rowcount)


def work_package_updated_at(record: dict[str, Any]) -> Optional[datetime]:
    wp = record.get("work_package") or {}
    return parse_ts(wp.get("updatedAt"))


def filter_work_packages_for_append(
    records: list[dict[str, Any]],
    db_updated: dict[int, datetime],
    *,
    overlap_hours: float = APPEND_OVERLAP_HOURS,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    overlap = timedelta(hours=overlap_hours)
    selected: list[dict[str, Any]] = []
    stats = {"total": len(records), "new": 0, "updated": 0, "skipped": 0}
    for record in records:
        wp_id = int(record["id"])
        zip_ts = work_package_updated_at(record)
        db_ts = db_updated.get(wp_id)
        if db_ts is None:
            selected.append(record)
            stats["new"] += 1
            continue
        if zip_ts is None:
            stats["skipped"] += 1
            continue
        if zip_ts >= db_ts - overlap:
            selected.append(record)
            stats["updated"] += 1
        else:
            stats["skipped"] += 1
    return selected, stats


def filter_bundle_for_append(
    conn,
    bundle: dict[str, Any],
    *,
    overlap_hours: float = APPEND_OVERLAP_HOURS,
) -> tuple[dict[str, Any], dict[str, Any]]:
    all_wps = list(bundle.get("work_packages") or [])
    db_map = fetch_wp_updated_at_map(conn)
    if not db_map:
        return bundle, {
            "incremental": False,
            "total": len(all_wps),
            "new": len(all_wps),
            "updated": 0,
            "skipped": 0,
        }

    selected_wps, stats = filter_work_packages_for_append(
        all_wps,
        db_map,
        overlap_hours=overlap_hours,
    )
    stats["incremental"] = True
    if not selected_wps:
        return {**bundle, "work_packages": [], "projects": []}, stats

    project_ids = {int(record["project_id"]) for record in selected_wps}
    projects = [
        item
        for item in (bundle.get("projects") or [])
        if int(item["id"]) in project_ids
    ]
    return {**bundle, "work_packages": selected_wps, "projects": projects}, stats


def empty_report_stats() -> dict[str, int]:
    return {
        "status_events_inserted": 0,
        "status_events_total": 0,
        "tasks_inserted": 0,
        "tasks_total": 0,
        "attachments_inserted": 0,
        "attachments_total": 0,
        "task_activities_inserted": 0,
        "task_activities_total": 0,
        "activity_lines_inserted": 0,
        "activity_lines_total": 0,
    }


def truncate_source_data(conn) -> None:
    with conn.cursor() as cur:
        tables = ", ".join(f"source.{name}" for name in SOURCE_DATA_TABLES)
        cur.execute(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE")


def collect_bundle_ids(bundle: dict[str, Any]) -> dict[str, list[int]]:
    project_ids: list[int] = []
    membership_ids: list[int] = []
    wp_ids: list[int] = []
    activity_ids: list[int] = []
    relation_ids: list[int] = []

    for item in bundle.get("projects") or []:
        project_ids.append(int(item["id"]))
        for membership in membership_elements(item):
            membership_ids.append(int(membership["id"]))

    for record in bundle.get("work_packages") or []:
        wp_ids.append(int(record["id"]))
        for activity in activity_elements(record):
            activity_ids.append(int(activity["id"]))
        for relation in relation_elements(record):
            relation_ids.append(int(relation["id"]))

    return {
        "project": project_ids,
        "membership": membership_ids,
        "work_package": wp_ids,
        "activity": activity_ids,
        "relation": relation_ids,
    }


def refresh_project_memberships(conn, project_ids: list[int]) -> None:
    if not project_ids:
        return
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM source.membership WHERE project_id = ANY(%s)",
            (project_ids,),
        )


def refresh_work_package_children(conn, wp_ids: list[int]) -> None:
    """Перезагрузка links / activities / relations для затронутых WP."""
    if not wp_ids:
        return
    with conn.cursor() as cur:
        cur.execute(
            """
            DELETE FROM source.work_package_link
            WHERE work_package_id = ANY(%s)
            """,
            (wp_ids,),
        )
        cur.execute(
            """
            DELETE FROM source.activity
            WHERE work_package_id = ANY(%s)
            """,
            (wp_ids,),
        )
        cur.execute(
            """
            DELETE FROM source.relation
            WHERE from_work_package_id = ANY(%s)
               OR to_work_package_id = ANY(%s)
            """,
            (wp_ids, wp_ids),
        )


def normalize_load_meta(meta: dict[str, Any]) -> dict[str, Any]:
    result = dict(meta or {})
    if result.get("scope"):
        return result
    if result.get("project_ids"):
        result["scope"] = "partial"
    else:
        result["scope"] = "all"
    return result


def insert_load_log(
    conn,
    meta: dict[str, Any],
    zip_path: Path,
) -> int:
    meta = normalize_load_meta(meta)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO source.load_log (
                exported_at, load_years, load_period_from, filter_by, load_mode, zip_path, meta
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                parse_ts(meta.get("exported_at")),
                meta.get("load_years"),
                parse_ts(meta.get("load_period_from")),
                meta.get("filter_by"),
                meta.get("load_mode"),
                str(zip_path),
                jsonb(meta),
            ),
        )
        row = cur.fetchone()
        return int(row[0])


def load_projects(
    conn,
    projects: Iterable[dict[str, Any]],
    *,
    upsert: bool = False,
) -> None:
    rows = []
    for item in projects:
        project = item.get("project") or {}
        rows.append(
            (
                int(item["id"]),
                project.get("identifier"),
                project.get("name") or f"project-{item['id']}",
                project.get("active"),
                parse_ts(item.get("loaded_at")),
                jsonb(project),
            )
        )
    if not rows:
        return
    conflict = ""
    if upsert:
        conflict = """
            ON CONFLICT (id) DO UPDATE SET
                identifier = EXCLUDED.identifier,
                name = EXCLUDED.name,
                active = EXCLUDED.active,
                loaded_at = EXCLUDED.loaded_at,
                payload = EXCLUDED.payload
        """
    with conn.cursor() as cur:
        execute_batch(
            cur,
            f"""
            INSERT INTO source.project (
                id, identifier, name, active, loaded_at, payload
            ) VALUES (%s, %s, %s, %s, %s, %s)
            {conflict}
            """,
            rows,
            page_size=BATCH_SIZE,
        )


def load_memberships(
    conn,
    projects: Iterable[dict[str, Any]],
    *,
    upsert: bool = False,
) -> None:
    rows = []
    for item in projects:
        project_id = int(item["id"])
        for membership in membership_elements(item):
            links = membership.get("_links") or {}
            principal = links.get("principal") or {}
            principal_href = principal.get("href")
            _, principal_id = parse_resource(principal_href)
            rows.append(
                (
                    int(membership["id"]),
                    project_id,
                    principal.get("title"),
                    principal_href,
                    principal_id,
                    parse_ts(membership.get("createdAt")),
                    jsonb(membership),
                )
            )
    if not rows:
        return
    conflict = ""
    if upsert:
        conflict = """
            ON CONFLICT (id) DO UPDATE SET
                project_id = EXCLUDED.project_id,
                principal_name = EXCLUDED.principal_name,
                principal_href = EXCLUDED.principal_href,
                principal_id = EXCLUDED.principal_id,
                created_at = EXCLUDED.created_at,
                payload = EXCLUDED.payload
        """
    with conn.cursor() as cur:
        execute_batch(
            cur,
            f"""
            INSERT INTO source.membership (
                id, project_id,
                principal_name, principal_href, principal_id, created_at, payload
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            {conflict}
            """,
            rows,
            page_size=BATCH_SIZE,
        )


def iter_work_package_rows(
    records: Iterable[dict[str, Any]],
    *,
    wp_ids: Optional[set[int]] = None,
) -> Iterator[tuple[Any, ...]]:
    for record in records:
        wp = record.get("work_package") or {}
        description = wp.get("description") or {}
        if not isinstance(description, dict):
            description = {}
        parent_id = parent_id_from_links(wp)
        if parent_id is not None and wp_ids is not None and parent_id not in wp_ids:
            parent_id = None
        yield (
            int(record["id"]),
            int(record["project_id"]),
            parent_id,
            wp.get("subject") or "",
            description.get("raw"),
            description.get("format"),
            wp.get("percentageDone"),
            wp.get("estimatedTime"),
            wp.get("spentTime"),
            wp.get("remainingTime"),
            parse_date(wp.get("startDate")),
            parse_date(wp.get("dueDate")),
            parse_date(wp.get("derivedStartDate")),
            parse_date(wp.get("derivedDueDate")),
            parse_ts(wp.get("createdAt")),
            parse_ts(wp.get("updatedAt")),
            wp.get("lockVersion"),
            scalar_custom_fields(wp),
            wp,
            parse_ts(record.get("loaded_at")),
        )


def null_orphan_parents(conn) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE source.work_package wp
            SET parent_id = NULL
            WHERE wp.parent_id IS NOT NULL
              AND NOT EXISTS (
                SELECT 1 FROM source.work_package p WHERE p.id = wp.parent_id
              )
            """
        )
        return cur.rowcount


def load_work_packages(
    conn,
    records: Iterable[dict[str, Any]],
    *,
    upsert: bool = False,
    wp_ids: Optional[set[int]] = None,
) -> None:
    rows = [
        row[:-3] + (jsonb(row[-3]), jsonb(row[-2]), row[-1])
        for row in iter_work_package_rows(records, wp_ids=wp_ids)
    ]
    if not rows:
        return
    conflict = ""
    if upsert:
        conflict = """
            ON CONFLICT (id) DO UPDATE SET
                project_id = EXCLUDED.project_id,
                parent_id = EXCLUDED.parent_id,
                subject = EXCLUDED.subject,
                description_raw = EXCLUDED.description_raw,
                description_format = EXCLUDED.description_format,
                percentage_done = EXCLUDED.percentage_done,
                estimated_time = EXCLUDED.estimated_time,
                spent_time = EXCLUDED.spent_time,
                remaining_time = EXCLUDED.remaining_time,
                start_date = EXCLUDED.start_date,
                due_date = EXCLUDED.due_date,
                derived_start_date = EXCLUDED.derived_start_date,
                derived_due_date = EXCLUDED.derived_due_date,
                created_at = EXCLUDED.created_at,
                updated_at = EXCLUDED.updated_at,
                lock_version = EXCLUDED.lock_version,
                custom_fields = EXCLUDED.custom_fields,
                payload = EXCLUDED.payload,
                loaded_at = EXCLUDED.loaded_at
        """
    with conn.cursor() as cur:
        execute_batch(
            cur,
            f"""
            INSERT INTO source.work_package (
                id, project_id, parent_id,
                subject, description_raw, description_format,
                percentage_done, estimated_time, spent_time, remaining_time,
                start_date, due_date, derived_start_date, derived_due_date,
                created_at, updated_at, lock_version,
                custom_fields, payload, loaded_at
            ) VALUES (
                %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s
            )
            {conflict}
            """,
            rows,
            page_size=BATCH_SIZE,
        )


def iter_link_rows(
    records: Iterable[dict[str, Any]],
) -> Iterator[tuple[Any, ...]]:
    for record in records:
        wp = record.get("work_package") or {}
        wp_id = int(record["id"])
        links = wp.get("_links") or {}
        for link_name in links:
            if not is_data_link(link_name):
                continue
            for ord_idx, entry in enumerate(link_entries(wp, link_name)):
                href = entry.get("href")
                resource_type, resource_id = parse_resource(href)
                yield (
                    wp_id,
                    link_name,
                    ord_idx,
                    href,
                    entry.get("title"),
                    resource_type,
                    resource_id,
                )


def load_work_package_links(
    conn,
    records: Iterable[dict[str, Any]],
) -> None:
    rows = list(iter_link_rows(records))
    if not rows:
        return
    with conn.cursor() as cur:
        execute_batch(
            cur,
            """
            INSERT INTO source.work_package_link (
                work_package_id, link_name, ord,
                href, title, resource_type, resource_id
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            rows,
            page_size=BATCH_SIZE,
        )


def iter_activity_rows(
    records: Iterable[dict[str, Any]],
) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]]]:
    activities: list[tuple[Any, ...]] = []
    details: list[tuple[Any, ...]] = []
    for record in records:
        wp_id = int(record["id"])
        for activity in activity_elements(record):
            activity_id = int(activity["id"])
            links = activity.get("_links") or {}
            user_link = links.get("user") or {}
            user_href = user_link.get("href")
            _, user_id = parse_resource(user_href)
            comment = activity.get("comment") or {}
            comment_raw = comment.get("raw", "") if isinstance(comment, dict) else ""
            activities.append(
                (
                    activity_id,
                    wp_id,
                    parse_ts(activity.get("createdAt")),
                    parse_ts(activity.get("updatedAt")),
                    activity.get("version"),
                    user_link.get("title"),
                    user_href,
                    user_id,
                    comment_raw.strip() if comment_raw else None,
                    activity,
                )
            )
            for ord_idx, detail in enumerate(activity.get("details") or []):
                details.append(
                    (
                        activity_id,
                        ord_idx,
                        detail.get("html"),
                        detail.get("raw"),
                    )
                )
    return activities, details


def load_activities(
    conn,
    records: Iterable[dict[str, Any]],
    *,
    upsert: bool = False,
) -> None:
    activity_rows, detail_rows = iter_activity_rows(records)
    db_activity_rows = [row[:-1] + (jsonb(row[-1]),) for row in activity_rows]
    activity_conflict = ""
    detail_conflict = ""
    if upsert:
        activity_conflict = """
            ON CONFLICT (id) DO UPDATE SET
                work_package_id = EXCLUDED.work_package_id,
                created_at = EXCLUDED.created_at,
                updated_at = EXCLUDED.updated_at,
                version = EXCLUDED.version,
                user_name = EXCLUDED.user_name,
                user_href = EXCLUDED.user_href,
                user_id = EXCLUDED.user_id,
                comment_raw = EXCLUDED.comment_raw,
                payload = EXCLUDED.payload
        """
        detail_conflict = """
            ON CONFLICT (activity_id, ord) DO UPDATE SET
                html = EXCLUDED.html,
                raw_text = EXCLUDED.raw_text
        """
    with conn.cursor() as cur:
        if db_activity_rows:
            execute_batch(
                cur,
                f"""
                INSERT INTO source.activity (
                    id, work_package_id,
                    created_at, updated_at, version,
                    user_name, user_href, user_id, comment_raw, payload
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                {activity_conflict}
                """,
                db_activity_rows,
                page_size=BATCH_SIZE,
            )
        if detail_rows:
            execute_batch(
                cur,
                f"""
                INSERT INTO source.activity_detail (
                    activity_id, ord, html, raw_text
                ) VALUES (%s, %s, %s, %s)
                {detail_conflict}
                """,
                detail_rows,
                page_size=BATCH_SIZE,
            )


def load_relations(
    conn,
    records: Iterable[dict[str, Any]],
    *,
    upsert: bool = False,
    wp_ids: Optional[set[int]] = None,
) -> None:
    by_id: dict[int, tuple[Any, ...]] = {}
    for record in records:
        for relation in relation_elements(record):
            links = relation.get("_links") or {}
            from_href = (links.get("from") or {}).get("href")
            to_href = (links.get("to") or {}).get("href")
            _, from_id = parse_resource(from_href)
            _, to_id = parse_resource(to_href)
            if from_id is None or to_id is None:
                continue
            if wp_ids is not None and (from_id not in wp_ids or to_id not in wp_ids):
                continue
            by_id[int(relation["id"])] = (
                int(relation["id"]),
                relation.get("type"),
                relation.get("reverseType"),
                relation.get("name"),
                relation.get("description"),
                from_id,
                to_id,
                jsonb(relation),
            )
    rows = list(by_id.values())
    if not rows:
        return
    conflict = ""
    if upsert:
        conflict = """
            ON CONFLICT (id) DO UPDATE SET
                relation_type = EXCLUDED.relation_type,
                reverse_type = EXCLUDED.reverse_type,
                name = EXCLUDED.name,
                description = EXCLUDED.description,
                from_work_package_id = EXCLUDED.from_work_package_id,
                to_work_package_id = EXCLUDED.to_work_package_id,
                payload = EXCLUDED.payload
        """
    with conn.cursor() as cur:
        execute_batch(
            cur,
            f"""
            INSERT INTO source.relation (
                id, relation_type, reverse_type, name, description,
                from_work_package_id, to_work_package_id, payload
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            {conflict}
            """,
            rows,
            page_size=BATCH_SIZE,
        )


def load_bundle_to_db(
    conn,
    bundle: dict[str, Any],
    *,
    replace: bool = True,
    incremental_append: bool = False,
    overlap_hours: float = APPEND_OVERLAP_HOURS,
) -> tuple[int, dict[str, Any], dict[str, Any]]:
    reconcile_stats: dict[str, Any] = {}
    if not replace:
        deleted_ids = resolve_deleted_wp_ids(conn, bundle)
        if deleted_ids:
            removed = delete_work_packages_by_ids(conn, deleted_ids)
            reconcile_stats = {
                "deleted_wp_ids": deleted_ids,
                "deleted_from_db": removed,
            }

    incremental_stats: dict[str, Any] = {}
    if replace:
        truncate_source_data(conn)
    elif incremental_append:
        bundle, incremental_stats = filter_bundle_for_append(
            conn,
            bundle,
            overlap_hours=overlap_hours,
        )

    zip_path = Path(bundle.get("zip_path") or default_zip_path())
    meta = normalize_load_meta(bundle.get("meta") or {})
    projects = bundle.get("projects") or []
    work_packages = bundle.get("work_packages") or []
    entity_ids = collect_bundle_ids(bundle)
    wp_id_set = set(entity_ids["work_package"])
    project_id_list = entity_ids["project"]
    upsert = not replace

    log_id = insert_load_log(conn, meta, zip_path)

    if upsert and incremental_append and not work_packages:
        stats = empty_report_stats()
        stats["incremental"] = incremental_stats
        if reconcile_stats:
            stats["reconcile"] = reconcile_stats
        return log_id, meta, stats

    existing_wp_ids = fetch_existing_wp_ids(conn) if upsert else set()
    parent_known_ids = wp_id_set | existing_wp_ids

    if upsert and project_id_list:
        refresh_project_memberships(conn, project_id_list)

    load_projects(conn, projects, upsert=upsert)
    load_memberships(conn, projects, upsert=upsert)
    load_work_packages(
        conn,
        work_packages,
        upsert=upsert,
        wp_ids=parent_known_ids,
    )
    null_orphan_parents(conn)

    if upsert:
        refresh_work_package_children(conn, entity_ids["work_package"])

    load_work_package_links(conn, work_packages)
    load_activities(conn, work_packages, upsert=upsert)
    load_relations(conn, work_packages, upsert=upsert, wp_ids=wp_id_set)

    report_stats = rebuild_report_tables(
        conn,
        bundle,
        replace=replace,
        wp_ids=wp_id_set,
    )
    if incremental_stats:
        report_stats["incremental"] = incremental_stats
    if reconcile_stats:
        report_stats["reconcile"] = reconcile_stats

    return log_id, meta, report_stats


def print_stats(conn) -> None:
    tables = (
        "project",
        "membership",
        "work_package",
        "work_package_link",
        "activity",
        "activity_detail",
        "relation",
    )
    with conn.cursor() as cur:
        for table in tables:
            cur.execute(f"SELECT COUNT(*) FROM source.{table}")
            print(f"  source.{table}: {cur.fetchone()[0]}")


def dry_run_counts(bundle: dict[str, Any]) -> dict[str, int]:
    work_packages = bundle.get("work_packages") or []
    link_count = sum(1 for _ in iter_link_rows(work_packages))
    activity_rows, detail_rows = iter_activity_rows(work_packages)
    relation_count = sum(len(relation_elements(r)) for r in work_packages)
    return {
        "projects": len(bundle.get("projects") or []),
        "work_packages": len(work_packages),
        "links": link_count,
        "activities": len(activity_rows),
        "activity_details": len(detail_rows),
        "relations": relation_count,
    }


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Загрузка load_open_project_py.zip в PostgreSQL (схема source)",
    )
    parser.add_argument(
        "zip",
        nargs="?",
        type=Path,
        default=None,
        help="Путь к load_open_project_py.zip (по умолчанию — в корне проекта)",
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="postgresql://user:pass@host:port/db (или DATABASE_URL)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Только разбор zip, без подключения к БД",
    )
    parser.add_argument(
        "--no-sync-nsi",
        action="store_true",
        help="Не синхронизировать nsi.ref_* после загрузки",
    )
    args = parser.parse_args(argv)

    zip_path = args.zip or default_zip_path()
    db_url = args.database_url or database_url()

    print(f"Архив: {zip_path}")
    if not args.dry_run:
        print(f"БД: {db_url.split('@')[-1] if '@' in db_url else db_url}")

    bundle = load_bundle_from_zip(zip_path)
    print(
        f"В архиве: проектов {len(bundle.get('projects', []))}, "
        f"work packages {len(bundle.get('work_packages', []))}"
    )

    if args.dry_run:
        counts = dry_run_counts(bundle)
        for key, value in counts.items():
            print(f"  {key}: {value}")
        print("Dry-run OK.")
        return 0

    conn = connect(db_url)
    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            cur.execute("SET CONSTRAINTS ALL DEFERRED")
        mode = resolve_db_load_mode(conn)
        print(
            f"Режим загрузки: {mode} "
            f"({'TRUNCATE + полная' if mode == 'full' else 'UPSERT изменённых WP'})"
        )
        log_id, meta, report_stats = load_bundle_to_db(
            conn,
            bundle,
            replace=(mode == "full"),
            incremental_append=(mode == "incremental"),
        )
        nsi_stats: dict[str, int] = {}
        if not args.no_sync_nsi:
            nsi_stats = sync_refs(conn, meta)
        conn.commit()
        print(f"load_log_id = {log_id} ({mode})")
        rec = report_stats.get("reconcile")
        if rec and rec.get("deleted_from_db"):
            print(
                f"  reconcile: удалено из БД {rec['deleted_from_db']} WP "
                f"(ids: {rec.get('deleted_wp_ids', [])[:10]}"
                f"{'…' if len(rec.get('deleted_wp_ids') or []) > 10 else ''})"
            )
        inc = report_stats.get("incremental")
        if inc:
            if inc.get("incremental"):
                print(
                    f"  инкремент: всего в zip {inc['total']}, "
                    f"новых {inc['new']}, обновлено {inc['updated']}, "
                    f"пропущено {inc['skipped']} (overlap {APPEND_OVERLAP_HOURS} ч)"
                )
            else:
                print(f"  первая загрузка в пустую БД: {inc['total']} WP")
        if (
            mode == "incremental"
            and inc
            and inc.get("incremental")
            and inc.get("skipped") == inc.get("total")
            and not report_stats.get("tasks_inserted")
        ):
            print("  изменений нет — source/report не обновлялись")
        print_stats(conn)
        print(
            f"  report.status_event: {report_stats['status_events_total']} "
            f"(+{report_stats['status_events_inserted']} из загрузки)"
        )
        print(
            f"  report.task: {report_stats['tasks_total']} "
            f"(+{report_stats['tasks_inserted']} из загрузки)"
        )
        print(
            f"  report.attachment: {report_stats['attachments_total']} "
            f"(+{report_stats['attachments_inserted']} из загрузки)"
        )
        print(
            f"  report.task_activity: {report_stats['task_activities_total']} "
            f"(+{report_stats['task_activities_inserted']} из загрузки, "
            f"lines {report_stats['activity_lines_total']})"
        )
        if nsi_stats:
            scope = "partial" if nsi_stats.get("scope_partial") else "all"
            print(f"nsi.sync_refs (scope={scope}):")
            for key, value in nsi_stats.items():
                if key != "scope_partial":
                    print(f"  {key}: {value}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    print("Готово.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
