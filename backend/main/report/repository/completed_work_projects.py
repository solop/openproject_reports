# -*- coding: utf-8 -*-
"""Отчёт «По проектам»: невыполненная структура без фильтра периода (SQL + сборка дерева)."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from report.domain.dates import format_ru_date_value

# Типы структурных узлов в порядке иерархии
STRUCTURE_TYPES = ("Основание", "Этап", "Направление", "Функц. задача")
STRUCTURE_TYPE_SET = frozenset(STRUCTURE_TYPES)
STRUCTURE_COMPLETED_STATUS = "Выполнена"
LEAF_WORK_TYPES = frozenset({"Задача", "Ошибка"})

HIERARCHY_DEPTH = {
    "Основание": 0,
    "Этап": 1,
    "Направление": 2,
    "Функц. задача": 3,
}

SQL_VISIBLE_STRUCTURE_IDS = """
WITH structure_types AS (
    SELECT unnest(%s::text[]) AS type_name
),
uncompleted AS (
    SELECT t.work_package_id
    FROM report.task t
    INNER JOIN structure_types st ON st.type_name = t.type_name
    WHERE t.status_name <> %s
),
ancestors AS (
    WITH RECURSIVE up AS (
        SELECT t.work_package_id, t.parent_id
        FROM report.task t
        INNER JOIN uncompleted u ON u.work_package_id = t.work_package_id
        UNION
        SELECT p.work_package_id, p.parent_id
        FROM report.task p
        INNER JOIN up c ON p.work_package_id = c.parent_id
        INNER JOIN structure_types st ON st.type_name = p.type_name
    )
    SELECT work_package_id FROM up
),
descendants AS (
    WITH RECURSIVE down AS (
        SELECT t.work_package_id
        FROM report.task t
        INNER JOIN uncompleted u ON u.work_package_id = t.work_package_id
        UNION
        SELECT c.work_package_id
        FROM report.task c
        INNER JOIN down d ON c.parent_id = d.work_package_id
        INNER JOIN structure_types st ON st.type_name = c.type_name
    )
    SELECT work_package_id FROM down
),
visible AS (
    SELECT work_package_id FROM uncompleted
    UNION
    SELECT work_package_id FROM ancestors
    UNION
    SELECT work_package_id FROM descendants
)
SELECT work_package_id FROM visible
"""

SQL_SUBTREE_TASK_ROWS = """
WITH structure_types AS (
    SELECT unnest(%s::text[]) AS type_name
),
uncompleted AS (
    SELECT t.work_package_id
    FROM report.task t
    INNER JOIN structure_types st ON st.type_name = t.type_name
    WHERE t.status_name <> %s
),
ancestors AS (
    WITH RECURSIVE up AS (
        SELECT t.work_package_id, t.parent_id
        FROM report.task t
        INNER JOIN uncompleted u ON u.work_package_id = t.work_package_id
        UNION
        SELECT p.work_package_id, p.parent_id
        FROM report.task p
        INNER JOIN up c ON p.work_package_id = c.parent_id
        INNER JOIN structure_types st ON st.type_name = p.type_name
    )
    SELECT work_package_id FROM up
),
descendants AS (
    WITH RECURSIVE down AS (
        SELECT t.work_package_id
        FROM report.task t
        INNER JOIN uncompleted u ON u.work_package_id = t.work_package_id
        UNION
        SELECT c.work_package_id
        FROM report.task c
        INNER JOIN down d ON c.parent_id = d.work_package_id
        INNER JOIN structure_types st ON st.type_name = c.type_name
    )
    SELECT work_package_id FROM down
),
visible AS (
    SELECT work_package_id FROM uncompleted
    UNION
    SELECT work_package_id FROM ancestors
    UNION
    SELECT work_package_id FROM descendants
),
subtree AS (
    WITH RECURSIVE st AS (
        SELECT work_package_id FROM visible
        UNION ALL
        SELECT t.work_package_id
        FROM report.task t
        INNER JOIN st s ON t.parent_id = s.work_package_id
    )
    SELECT work_package_id FROM st
)
SELECT
    t.work_package_id,
    t.project_name,
    t.subject,
    t.type_name,
    t.status_name,
    t.parent_id,
    t.progress,
    t.start_date,
    t.due_date
FROM report.task t
INNER JOIN subtree s ON s.work_package_id = t.work_package_id
ORDER BY t.work_package_id
"""

SQL_LEAF_IDS_BY_ROOT = """
WITH structure_types AS (
    SELECT unnest(%s::text[]) AS type_name
),
uncompleted AS (
    SELECT t.work_package_id
    FROM report.task t
    INNER JOIN structure_types st ON st.type_name = t.type_name
    WHERE t.status_name <> %s
),
ancestors AS (
    WITH RECURSIVE up AS (
        SELECT t.work_package_id, t.parent_id
        FROM report.task t
        INNER JOIN uncompleted u ON u.work_package_id = t.work_package_id
        UNION
        SELECT p.work_package_id, p.parent_id
        FROM report.task p
        INNER JOIN up c ON p.work_package_id = c.parent_id
        INNER JOIN structure_types st ON st.type_name = p.type_name
    )
    SELECT work_package_id FROM up
),
descendants AS (
    WITH RECURSIVE down AS (
        SELECT t.work_package_id
        FROM report.task t
        INNER JOIN uncompleted u ON u.work_package_id = t.work_package_id
        UNION
        SELECT c.work_package_id
        FROM report.task c
        INNER JOIN down d ON c.parent_id = d.work_package_id
        INNER JOIN structure_types st ON st.type_name = c.type_name
    )
    SELECT work_package_id FROM down
),
visible AS (
    SELECT work_package_id FROM uncompleted
    UNION
    SELECT work_package_id FROM ancestors
    UNION
    SELECT work_package_id FROM descendants
),
walk AS (
    WITH RECURSIVE w AS (
        SELECT v.work_package_id AS root_id, v.work_package_id AS node_id
        FROM visible v
        UNION ALL
        SELECT w.root_id, c.work_package_id
        FROM w
        INNER JOIN report.task c ON c.parent_id = w.node_id
    )
    SELECT root_id, node_id FROM w
)
SELECT
    w.root_id,
    array_agg(w.node_id ORDER BY w.node_id)
        FILTER (WHERE t.type_name = ANY(%s))
        AS leaf_ids
FROM walk w
INNER JOIN report.task t ON t.work_package_id = w.node_id
GROUP BY w.root_id
"""


def _structure_params() -> tuple[list[str], str, list[str]]:
    """Общие параметры SQL для CTE visible."""
    return (list(STRUCTURE_TYPES), STRUCTURE_COMPLETED_STATUS, list(LEAF_WORK_TYPES))


def _row_to_task(row: tuple) -> dict[str, Any]:
    wp_id, project, subject, type_name, status, parent_id, progress, start_date, due_date = row
    return {
        "id": int(wp_id),
        "project": project or "—",
        "subject": subject or "—",
        "type": type_name or "—",
        "status": status or "—",
        "parent_id": int(parent_id) if parent_id is not None else None,
        "progress": int(progress or 0),
        "start_date": format_ru_date_value(start_date),
        "due_date": format_ru_date_value(due_date),
    }


def _load_visible_structure_ids(conn) -> set[int]:
    """Id структурных узлов: невыполненные + предки + структурные потомки."""
    type_list, completed, _leaf = _structure_params()
    with conn.cursor() as cur:
        cur.execute(SQL_VISIBLE_STRUCTURE_IDS, (type_list, completed))
        return {int(row[0]) for row in cur.fetchall()}


def _load_subtree_tasks(conn) -> dict[int, dict[str, Any]]:
    """Задачи: visible-структура + все потомки (для цепочек и leaf id)."""
    params = _structure_params()
    with conn.cursor() as cur:
        cur.execute(SQL_SUBTREE_TASK_ROWS, params[:2])
        return {int(row[0]): _row_to_task(row) for row in cur.fetchall()}


def _load_leaf_ids_by_root(conn) -> dict[int, list[int]]:
    """Дочерние «Задача»/«Ошибка» под каждым видимым структурным узлом."""
    type_list, completed, leaf_types = _structure_params()
    with conn.cursor() as cur:
        cur.execute(SQL_LEAF_IDS_BY_ROOT, (type_list, completed, leaf_types))
        result: dict[int, list[int]] = {}
        for root_id, leaf_ids in cur.fetchall():
            result[int(root_id)] = [int(tid) for tid in (leaf_ids or [])]
        return result


def _build_ancestor_chain(task: dict[str, Any], task_map: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    chain: list[dict[str, Any]] = []
    parent_id = task.get("parent_id")
    while parent_id is not None:
        parent = task_map.get(int(parent_id))
        if not parent:
            break
        chain.append(
            {
                "id": parent["id"],
                "type": parent.get("type") or "—",
                "subject": parent.get("subject") or "—",
            }
        )
        parent_id = parent.get("parent_id")
    chain.reverse()
    return chain


def _get_structure_chain(node_id: int, task_map: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    node = task_map.get(node_id)
    if not node:
        return []
    ancestors = [item for item in _build_ancestor_chain(node, task_map) if item["type"] in STRUCTURE_TYPE_SET]
    return [
        *ancestors,
        {"id": node["id"], "type": node.get("type") or "—", "subject": node.get("subject") or "—"},
    ]


def _extract_visible_path(
    node_id: int,
    visible_ids: set[int],
    task_map: dict[int, dict[str, Any]],
) -> dict[str, dict[str, Any] | None]:
    chain = [n for n in _get_structure_chain(node_id, task_map) if n["id"] in visible_ids]
    return {
        "Основание": next((n for n in chain if n["type"] == "Основание"), None),
        "Этап": next((n for n in chain if n["type"] == "Этап"), None),
        "Направление": next((n for n in chain if n["type"] == "Направление"), None),
        "Функц. задача": next((n for n in chain if n["type"] == "Функц. задача"), None),
    }


def _add_path_to_tree(roots: dict[int, dict], path: dict[str, dict[str, Any] | None]) -> None:
    level = roots
    for type_name in STRUCTURE_TYPES:
        node = path.get(type_name)
        if not node:
            break
        node_id = int(node["id"])
        if node_id not in level:
            level[node_id] = {
                "id": node_id,
                "type": node["type"],
                "subject": node["subject"],
                "depth": HIERARCHY_DEPTH[type_name],
                "children": {},
            }
        level = level[node_id]["children"]


def _flatten_tree(
    roots: dict[int, dict],
    task_map: dict[int, dict[str, Any]],
    leaf_ids_by_root: dict[int, list[int]],
    parent_number: str = "",
) -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []
    sorted_roots = sorted(roots.values(), key=lambda n: (n["subject"], n["id"]))
    for index, node in enumerate(sorted_roots):
        number = f"{parent_number}.{index + 1}" if parent_number else str(index + 1)
        node_id = int(node["id"])
        structure_task = task_map.get(node_id)
        task_ids = leaf_ids_by_root.get(node_id, [])
        lines.append(
            {
                "id": node_id,
                "type": node["type"],
                "subject": node["subject"],
                "depth": node["depth"],
                "number": number,
                "progress": structure_task.get("progress", 0) if structure_task else 0,
                "start_date": structure_task.get("start_date", "—") if structure_task else "—",
                "due_date": structure_task.get("due_date", "—") if structure_task else "—",
                "task_count": len(task_ids),
                "task_ids": task_ids,
            }
        )
        lines.extend(
            _flatten_tree(node["children"], task_map, leaf_ids_by_root, number),
        )
    return lines


def fetch_completed_work_projects_report(conn) -> dict[str, Any]:
    """
    Невыполненная структура по проектам.

    Фильтр периода не используется. Видимые узлы: невыполненные структуры,
    их предки и структурные потомки (в т.ч. выполненные).
    """
    task_map = _load_subtree_tasks(conn)
    visible_ids = _load_visible_structure_ids(conn)
    if not visible_ids:
        return {"total": 0, "rows": []}

    leaf_ids_by_root = _load_leaf_ids_by_root(conn)

    by_project: dict[str, dict[int, dict]] = defaultdict(dict)
    for node_id in visible_ids:
        task = task_map.get(node_id)
        if not task or task.get("type") not in STRUCTURE_TYPE_SET:
            continue
        project = task.get("project") or "—"
        _add_path_to_tree(by_project[project], _extract_visible_path(node_id, visible_ids, task_map))

    rows: list[dict[str, Any]] = []
    for project in sorted(by_project.keys(), key=lambda name: name.lower()):
        hierarchy = _flatten_tree(by_project[project], task_map, leaf_ids_by_root)
        task_ids = sorted({tid for line in hierarchy for tid in line["task_ids"]})
        rows.append(
            {
                "project": project,
                "hierarchy": hierarchy,
                "totalTasks": len(hierarchy),
                "task_ids": task_ids,
            }
        )
    rows.sort(key=lambda row: (-row["totalTasks"], row["project"].lower()))

    return {"total": len(visible_ids), "rows": rows}
