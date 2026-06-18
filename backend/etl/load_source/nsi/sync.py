# -*- coding: utf-8 -*-
"""Синхронизация nsi.ref_* из source после load_source."""

from __future__ import annotations

from typing import Any, Optional

USER_LINK_NAMES = frozenset({
    "author",
    "assignee",
    "responsible",
    "customField6",
    "customField7",
    "customField13",
})


def project_scope(meta: dict[str, Any]) -> tuple[str, Optional[list[int]]]:
    """Возвращает (scope, project_ids | None). scope: all | partial."""
    scope = meta.get("scope")
    project_ids = meta.get("project_ids")
    if scope == "partial" or project_ids:
        ids = [int(x) for x in (project_ids or [])]
        return "partial", ids or None
    return "all", None


def _upsert_projects(conn, project_filter_sql: str, params: tuple[Any, ...]) -> int:
    sql = f"""
        INSERT INTO nsi.ref_project (id, identifier, name, active, first_seen, last_seen)
        SELECT
            p.id,
            p.identifier,
            p.name,
            p.active,
            NOW(),
            NOW()
        FROM source.project p
        WHERE 1 = 1 {project_filter_sql}
        ON CONFLICT (id) DO UPDATE SET
            identifier = EXCLUDED.identifier,
            name = EXCLUDED.name,
            active = EXCLUDED.active,
            last_seen = NOW()
    """
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.rowcount


def _upsert_link_refs(
    conn,
    table: str,
    link_name: str,
    wp_filter_sql: str,
    params: tuple[Any, ...],
) -> int:
    sql = f"""
        INSERT INTO nsi.{table} (name, first_seen, last_seen)
        SELECT DISTINCT
            TRIM(l.title),
            NOW(),
            NOW()
        FROM source.work_package wp
        JOIN source.work_package_link l ON l.work_package_id = wp.id
        WHERE l.link_name = %s
          AND l.title IS NOT NULL
          AND TRIM(l.title) <> ''
          {wp_filter_sql}
        ON CONFLICT (name) DO UPDATE SET
            last_seen = NOW()
    """
    with conn.cursor() as cur:
        cur.execute(sql, (link_name, *params))
        return cur.rowcount


def _upsert_persons(
    conn,
    *,
    partial: bool,
    project_ids: Optional[list[int]],
) -> int:
    membership_where = ""
    wp_where = ""
    m_params: tuple[Any, ...] = ()
    w_params: tuple[Any, ...] = ()
    if partial and project_ids:
        membership_where = "AND m.project_id = ANY(%s)"
        wp_where = "AND wp.project_id = ANY(%s)"
        m_params = (project_ids,)
        w_params = (project_ids,)

    sql_membership = f"""
        INSERT INTO nsi.ref_person (id, full_name, login, first_seen, last_seen)
        SELECT DISTINCT
            m.principal_id,
            COALESCE(NULLIF(TRIM(m.principal_name), ''), 'user-' || m.principal_id::text),
            NULL,
            NOW(),
            NOW()
        FROM source.membership m
        WHERE m.principal_id IS NOT NULL
          {membership_where}
        ON CONFLICT (id) DO UPDATE SET
            full_name = EXCLUDED.full_name,
            last_seen = NOW()
    """
    sql_links = f"""
        INSERT INTO nsi.ref_person (id, full_name, login, first_seen, last_seen)
        SELECT DISTINCT
            l.resource_id,
            COALESCE(NULLIF(TRIM(l.title), ''), 'user-' || l.resource_id::text),
            NULL,
            NOW(),
            NOW()
        FROM source.work_package wp
        JOIN source.work_package_link l ON l.work_package_id = wp.id
        WHERE l.resource_id IS NOT NULL
          AND (
              l.link_name = ANY(%s)
              OR l.resource_type IN ('users', 'user')
          )
          {wp_where}
        ON CONFLICT (id) DO UPDATE SET
            full_name = EXCLUDED.full_name,
            last_seen = NOW()
    """
    with conn.cursor() as cur:
        cur.execute(sql_membership, m_params)
        count_m = cur.rowcount
        cur.execute(sql_links, (list(USER_LINK_NAMES), *w_params))
        count_l = cur.rowcount
    return count_m + count_l


def refresh_excluded_projects(conn) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO nsi.excluded_project (project_id, reason, updated_at)
            SELECT p.id, s.reason, NOW()
            FROM nsi._seed_excluded_project_name s
            JOIN nsi.ref_project p ON p.name = s.project_name
            ON CONFLICT (project_id) DO UPDATE SET
                reason = EXCLUDED.reason,
                updated_at = NOW()
            """
        )
        return cur.rowcount


def sync_refs(conn, meta: Optional[dict[str, Any]] = None) -> dict[str, int]:
    """
    UPSERT справочников nsi из source (одна актуальная копия).
    meta — из zip; при partial обновляет только затронутые проекты.
    """
    meta = meta or {}
    scope, project_ids = project_scope(meta)

    if scope == "partial" and project_ids:
        project_filter = "AND p.id = ANY(%s)"
        wp_filter = "AND wp.project_id = ANY(%s)"
        p_params: tuple[Any, ...] = (project_ids,)
        w_params: tuple[Any, ...] = (project_ids,)
    else:
        project_filter = ""
        wp_filter = ""
        p_params = ()
        w_params = ()

    is_partial = scope == "partial" and bool(project_ids)
    stats = {
        "scope_partial": 1 if is_partial else 0,
        "ref_project": _upsert_projects(conn, project_filter, p_params),
        "ref_status": _upsert_link_refs(conn, "ref_status", "status", wp_filter, w_params),
        "ref_wp_type": _upsert_link_refs(conn, "ref_wp_type", "type", wp_filter, w_params),
        "ref_priority": _upsert_link_refs(conn, "ref_priority", "priority", wp_filter, w_params),
        "ref_person": _upsert_persons(
            conn,
            partial=is_partial,
            project_ids=project_ids,
        ),
        "excluded_project": refresh_excluded_projects(conn),
    }
    return stats
