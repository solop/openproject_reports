# -*- coding: utf-8 -*-
"""Импорт project_teams.json в nsi.project_team* (проекты по ref_project.id)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Optional

from db.config import database_url, default_project_root
from db.pg import connect

ROLE_MAP = {
    "developers": "developer",
    "technologists": "technologist",
    "testers": "tester",
}


def default_teams_path() -> Path:
    return default_project_root() / "project_teams.json"


def load_teams_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def resolve_project_id(cur, name: str) -> Optional[int]:
    cur.execute(
        """
        SELECT id FROM nsi.ref_project
        WHERE name = %s
        ORDER BY last_seen DESC
        LIMIT 1
        """,
        (name.strip(),),
    )
    row = cur.fetchone()
    return int(row[0]) if row else None


def resolve_person_id(cur, full_name: str) -> Optional[int]:
    cur.execute(
        """
        SELECT id FROM nsi.ref_person
        WHERE full_name = %s
        ORDER BY last_seen DESC
        LIMIT 1
        """,
        (full_name.strip(),),
    )
    row = cur.fetchone()
    return int(row[0]) if row else None


def import_team(cur, team: dict[str, Any]) -> dict[str, int]:
    team_id = team["id"]
    lead = team.get("team_lead") or {}
    stats = {"projects_linked": 0, "projects_skipped": 0, "members": 0}

    cur.execute(
        """
        INSERT INTO nsi.project_team (
            id, name, team_lead_name, team_lead_login, active, updated_at
        ) VALUES (%s, %s, %s, %s, TRUE, NOW())
        ON CONFLICT (id) DO UPDATE SET
            name = EXCLUDED.name,
            team_lead_name = EXCLUDED.team_lead_name,
            team_lead_login = EXCLUDED.team_lead_login,
            updated_at = NOW()
        """,
        (
            team_id,
            team.get("name") or team_id,
            (lead.get("full_name") or "").strip() or None,
            (lead.get("openproject_login") or "").strip() or None,
        ),
    )

    cur.execute(
        "DELETE FROM nsi.project_team_project WHERE team_id = %s",
        (team_id,),
    )
    for project in team.get("projects") or []:
        if not project.get("active", True):
            continue
        pname = (project.get("name") or "").strip()
        if not pname:
            continue
        pid = resolve_project_id(cur, pname)
        if pid is None:
            stats["projects_skipped"] += 1
            print(f"  WARN: проект не найден в nsi.ref_project: {pname!r}")
            continue
        cur.execute(
            """
            INSERT INTO nsi.project_team_project (team_id, project_id, active)
            VALUES (%s, %s, TRUE)
            ON CONFLICT (team_id, project_id) DO UPDATE SET active = TRUE
            """,
            (team_id, pid),
        )
        stats["projects_linked"] += 1

    cur.execute(
        "DELETE FROM nsi.project_team_member WHERE team_id = %s",
        (team_id,),
    )
    for json_role, db_role in ROLE_MAP.items():
        for member in team.get(json_role) or []:
            if not member.get("active", True):
                continue
            person_name = (member.get("full_name") or "").strip()
            if not person_name:
                continue
            person_id = resolve_person_id(cur, person_name)
            cur.execute(
                """
                INSERT INTO nsi.project_team_member (
                    team_id, role, person_name, person_id, active
                ) VALUES (%s, %s, %s, %s, TRUE)
                ON CONFLICT (team_id, role, person_name) DO UPDATE SET
                    person_id = EXCLUDED.person_id,
                    active = TRUE
                """,
                (team_id, db_role, person_name, person_id),
            )
            stats["members"] += 1

    return stats


def import_all(conn, data: dict[str, Any]) -> dict[str, int]:
    totals = {"teams": 0, "projects_linked": 0, "projects_skipped": 0, "members": 0}
    with conn.cursor() as cur:
        for team in data.get("teams") or []:
            print(f"Команда: {team.get('id')} — {team.get('name')}")
            stats = import_team(cur, team)
            for key in ("projects_linked", "projects_skipped", "members"):
                totals[key] += stats[key]
            totals["teams"] += 1
    return totals


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Импорт project_teams.json в схему nsi",
    )
    parser.add_argument(
        "json_path",
        nargs="?",
        type=Path,
        default=None,
        help="Путь к project_teams.json",
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="postgresql://... (или DATABASE_URL)",
    )
    args = parser.parse_args(argv)

    path = args.json_path or default_teams_path()
    if not path.is_file():
        print(f"ERROR: файл не найден: {path}", file=sys.stderr)
        return 1

    data = load_teams_json(path)
    print(f"Файл: {path}")
    print(f"updated_at в JSON: {data.get('updated_at', '—')}")

    conn = connect(args.database_url or database_url())
    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM nsi.ref_project")
            if cur.fetchone()[0] == 0:
                print(
                    "ERROR: nsi.ref_project пуст. Сначала выполните load_source.",
                    file=sys.stderr,
                )
                conn.rollback()
                return 1
        totals = import_all(conn, data)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    print(
        f"Готово: команд {totals['teams']}, "
        f"проектов привязано {totals['projects_linked']}, "
        f"пропущено {totals['projects_skipped']}, "
        f"участников {totals['members']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
