# -*- coding: utf-8 -*-
"""Сверка report.task / report.attachment с etl.load_source.task_builder."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parent.parent.parent
_MAIN = _BACKEND / "main"
for _path in (_BACKEND, _MAIN):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from db.config import database_url, default_zip_path
from db.pg import connect
from etl.load_source.bundle import load_bundle_from_zip
from etl.load_source.task_builder import build_tasks_from_bundle

TASK_FIELDS = (
    "project",
    "subject",
    "type",
    "status",
    "priority",
    "author",
    "assignee",
    "developer",
    "technologist",
    "tester",
    "project_team",
    "parent_id",
    "parent_subject",
    "progress",
    "estimated",
    "spent",
    "created",
    "updated",
    "description",
)


def _loaded_wp_ids(bundle: dict) -> set[int]:
    return {
        int(record["id"])
        for record in bundle.get("work_packages", [])
        if record.get("id") is not None
    }


def _norm_task(task: dict, loaded_wp_ids: set[int]) -> dict:
    parent_id = task.get("parent_id")
    if parent_id is not None and int(parent_id) not in loaded_wp_ids:
        parent_id = None
    return {
        **{field: task.get(field) for field in TASK_FIELDS if field != "parent_id"},
        "parent_id": parent_id,
        "attachments": list(task.get("attachments") or []),
    }


def python_tasks(bundle: dict) -> dict[int, dict]:
    loaded_wp_ids = _loaded_wp_ids(bundle)
    return {
        int(t["id"]): _norm_task(t, loaded_wp_ids)
        for t in build_tasks_from_bundle(bundle)
    }


def db_tasks(conn) -> dict[int, dict]:
    with conn.cursor() as cur:
        cur.execute(
            """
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
                t.created_display,
                t.updated_display,
                t.description,
                COALESCE(
                    array_agg(a.filename ORDER BY a.ord)
                        FILTER (WHERE a.filename IS NOT NULL),
                    ARRAY[]::TEXT[]
                ) AS attachments
            FROM report.task t
            LEFT JOIN report.attachment a ON a.work_package_id = t.work_package_id
            GROUP BY t.work_package_id, t.project_name, t.subject, t.type_name,
                     t.status_name, t.priority_name, t.author_name, t.assignee_name,
                     t.developer_name, t.technologist_name, t.tester_name,
                     t.project_team, t.parent_id, t.parent_subject, t.progress,
                     t.estimated_hours, t.spent_hours, t.created_display,
                     t.updated_display, t.description
            ORDER BY t.work_package_id
            """
        )
        result: dict[int, dict] = {}
        for row in cur.fetchall():
            estimated = float(row[15]) if row[15] is not None else None
            spent = float(row[16]) if row[16] is not None else None
            result[int(row[0])] = {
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
                "estimated": estimated,
                "spent": spent,
                "created": row[17],
                "updated": row[18],
                "description": row[19] or "",
                "attachments": list(row[20] or []),
            }
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Сверка report.task с Python")
    parser.add_argument("zip", nargs="?", default=None)
    parser.add_argument("--database-url", default=None)
    parser.add_argument("--show", type=int, default=3, help="Примеров расхождений")
    args = parser.parse_args(argv)

    zip_path = args.zip or default_zip_path()
    bundle = load_bundle_from_zip(zip_path)
    py_map = python_tasks(bundle)

    conn = connect(args.database_url or database_url())
    try:
        db_map = db_tasks(conn)
    finally:
        conn.close()

    py_ids = set(py_map)
    db_ids = set(db_map)
    only_py = py_ids - db_ids
    only_db = db_ids - py_ids
    common = py_ids & db_ids

    field_mismatch = 0
    attachment_mismatch = 0
    examples: list[str] = []
    for task_id in common:
        py = py_map[task_id]
        db = db_map[task_id]
        if py["attachments"] != db["attachments"]:
            attachment_mismatch += 1
            if len(examples) < args.show:
                examples.append(
                    f"id={task_id} attachments py={py['attachments']!r} db={db['attachments']!r}"
                )
        for field in TASK_FIELDS:
            if py.get(field) != db.get(field):
                field_mismatch += 1
                if len(examples) < args.show:
                    examples.append(
                        f"id={task_id} {field} py={py.get(field)!r} db={db.get(field)!r}"
                    )
                break

    print(f"Python задач:              {len(py_map)}")
    print(f"БД report.task:            {len(db_map)}")
    print(f"Только в Python:           {len(only_py)}")
    print(f"Только в БД:               {len(only_db)}")
    print(f"Расхождения полей:         {field_mismatch}")
    print(f"Расхождения вложений:      {attachment_mismatch}")

    if examples:
        print("\nПримеры:")
        for line in examples:
            print(" ", line)

    ok = not only_py and not only_db and field_mismatch == 0 and attachment_mismatch == 0
    print("\nOK" if ok else "РАСХОЖДЕНИЯ")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
