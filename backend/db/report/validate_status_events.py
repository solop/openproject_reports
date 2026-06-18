# -*- coding: utf-8 -*-
"""Сверка report.status_event (таблица) с ETL activity_parser."""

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
from etl.load_source.build_report import build_status_changes_from_bundle
from etl.load_source.bundle import load_bundle_from_zip


def python_events(bundle: dict) -> list[dict]:
    changes = build_status_changes_from_bundle(bundle)
    grouped: dict[tuple[int, str], dict] = {}
    for item in changes:
        wp_id = int(item["work_package_id"])
        changed_at = item.get("changed_at") or ""
        key = (wp_id, changed_at)
        grouped[key] = item
    return list(grouped.values())


def db_events(conn) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                work_package_id,
                changed_at,
                activity_id,
                from_status,
                to_status,
                user_name
            FROM report.status_event
            ORDER BY work_package_id, changed_at, activity_id
            """
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def norm_ts(value) -> str:
    if value is None:
        return ""
    return value.isoformat().replace("+00:00", "Z")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Сверка report.status_event с Python")
    parser.add_argument("zip", nargs="?", default=None)
    parser.add_argument("--database-url", default=None)
    parser.add_argument("--show", type=int, default=5, help="Примеров расхождений")
    args = parser.parse_args(argv)

    zip_path = args.zip or default_zip_path()
    bundle = load_bundle_from_zip(zip_path)
    py_list = python_events(bundle)

    conn = connect(args.database_url or database_url())
    try:
        sql_list = db_events(conn)
    finally:
        conn.close()

    def py_key(item: dict) -> tuple:
        return (
            int(item["work_package_id"]),
            item.get("changed_at") or "",
        )

    def db_key(item: dict) -> tuple:
        return (
            int(item["work_package_id"]),
            norm_ts(item["changed_at"]),
        )

    py_map = {py_key(x): x for x in py_list}
    db_map = {db_key(x): x for x in sql_list}

    py_keys = set(py_map)
    db_keys = set(db_map)

    only_py = py_keys - db_keys
    only_db = db_keys - py_keys
    common = py_keys & db_keys

    status_mismatch = 0
    for key in common:
        py = py_map[key]
        db = db_map[key]
        if (py.get("from_status"), py.get("to_status")) != (
            db.get("from_status"),
            db.get("to_status"),
        ):
            status_mismatch += 1

    print(f"Python событий (после группировки): {len(py_list)}")
    print(f"БД report.status_event:            {len(sql_list)}")
    print(f"Только в Python:                  {len(only_py)}")
    print(f"Только в БД:                      {len(only_db)}")
    print(f"Общих ключей, расхождение статуса: {status_mismatch}")

    if only_py and args.show:
        print("\nПримеры только в Python:")
        for key in list(only_py)[: args.show]:
            print(" ", key, py_map[key].get("from_status"), "->", py_map[key].get("to_status"))

    if only_db and args.show:
        print("\nПримеры только в БД:")
        for key in list(only_db)[: args.show]:
            db = db_map[key]
            print(" ", key, db.get("from_status"), "->", db.get("to_status"))

    ok = not only_py and not only_db and status_mismatch == 0
    print("\nOK" if ok else "РАСХОЖДЕНИЯ")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
