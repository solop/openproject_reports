# -*- coding: utf-8 -*-
"""Сверка report.task_activity с etl.load_source.task_builder."""

from __future__ import annotations

import argparse
import json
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
from etl.load_source.task_builder import build_task_activities_from_bundle


def _norm_activity(activity: dict) -> dict:
    return {
        "activity_id": activity.get("activity_id"),
        "changed_at": activity.get("changed_at") or "",
        "changed_at_display": activity.get("changed_at_display") or "—",
        "user": activity.get("user") or "—",
        "comment": activity.get("comment") or "",
        "lines": [
            {
                "field": line.get("field") or "—",
                "from": line.get("from") or "—",
                "to": line.get("to") or "—",
            }
            for line in (activity.get("lines") or [])
        ],
    }


def python_activities(bundle: dict) -> dict[str, list[dict]]:
    return {
        wp_key: [_norm_activity(item) for item in items]
        for wp_key, items in build_task_activities_from_bundle(bundle).items()
    }


def db_activities(conn) -> dict[str, list[dict]]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                ta.work_package_id,
                ta.activity_id,
                ta.changed_at,
                ta.changed_at_display,
                ta.user_name,
                ta.comment,
                COALESCE(
                    jsonb_agg(
                        jsonb_build_object(
                            'field', al.field_name,
                            'from', al.from_value,
                            'to', al.to_value
                        )
                        ORDER BY al.ord
                    ) FILTER (WHERE al.activity_id IS NOT NULL),
                    '[]'::jsonb
                ) AS lines
            FROM report.task_activity ta
            LEFT JOIN report.activity_line al ON al.activity_id = ta.activity_id
            GROUP BY
                ta.work_package_id,
                ta.activity_id,
                ta.changed_at,
                ta.changed_at_display,
                ta.user_name,
                ta.comment
            ORDER BY ta.work_package_id, ta.changed_at, ta.activity_id
            """
        )
        grouped: dict[str, list[dict]] = {}
        for wp_id, activity_id, changed_at, display, user_name, comment, lines in cur.fetchall():
            wp_key = str(int(wp_id))
            grouped.setdefault(wp_key, []).append(
                {
                    "activity_id": int(activity_id),
                    "changed_at": changed_at.isoformat().replace("+00:00", "Z")
                    if changed_at is not None
                    else "",
                    "changed_at_display": display or "—",
                    "user": user_name or "—",
                    "comment": comment or "",
                    "lines": lines if isinstance(lines, list) else json.loads(lines or "[]"),
                }
            )
    return grouped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Сверка report.task_activity с Python")
    parser.add_argument("zip", nargs="?", default=None)
    parser.add_argument("--database-url", default=None)
    parser.add_argument("--show", type=int, default=3)
    args = parser.parse_args(argv)

    zip_path = args.zip or default_zip_path()
    bundle = load_bundle_from_zip(zip_path)
    py_map = python_activities(bundle)

    conn = connect(args.database_url or database_url())
    try:
        db_map = db_activities(conn)
    finally:
        conn.close()

    py_keys = set(py_map)
    db_keys = set(db_map)
    only_py = py_keys - db_keys
    only_db = db_keys - py_keys

    activity_count_py = sum(len(v) for v in py_map.values())
    activity_count_db = sum(len(v) for v in db_map.values())

    mismatch = 0
    examples: list[str] = []
    for wp_key in sorted(py_keys & db_keys):
        py_items = py_map[wp_key]
        db_items = db_map[wp_key]
        if len(py_items) != len(db_items):
            mismatch += 1
            if len(examples) < args.show:
                examples.append(f"wp={wp_key} count py={len(py_items)} db={len(db_items)}")
            continue
        for py_item, db_item in zip(py_items, db_items):
            if _norm_activity(py_item) != _norm_activity(db_item):
                mismatch += 1
                if len(examples) < args.show:
                    examples.append(f"wp={wp_key} activity={py_item.get('activity_id')}")
                break

    print(f"Python задач с журналом:   {len(py_map)}")
    print(f"БД задач с журналом:       {len(db_map)}")
    print(f"Python записей журнала:    {activity_count_py}")
    print(f"БД записей журнала:        {activity_count_db}")
    print(f"Только в Python (wp):       {len(only_py)}")
    print(f"Только в БД (wp):           {len(only_db)}")
    print(f"Расхождения:                {mismatch}")

    if examples:
        print("\nПримеры:")
        for line in examples:
            print(" ", line)

    ok = (
        not only_py
        and not only_db
        and mismatch == 0
        and activity_count_py == activity_count_db
    )
    print("\nOK" if ok else "РАСХОЖДЕНИЯ")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
