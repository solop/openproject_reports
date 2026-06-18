# -*- coding: utf-8 -*-
"""Справочник проектных команд (nsi.project_team*)."""

from __future__ import annotations

from datetime import datetime
from typing import Any


def load_ref_persons(conn) -> list[dict[str, Any]]:
    """Справочник участников OpenProject для состава команд."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, full_name, login
            FROM nsi.ref_person
            ORDER BY full_name, id
            """
        )
        return [
            {
                "id": int(row[0]),
                "full_name": row[1],
                "login": row[2] or "",
            }
            for row in cur.fetchall()
        ]


def load_ref_projects(conn) -> list[dict[str, Any]]:
    """Справочник проектов OpenProject для привязки к командам."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, name
            FROM nsi.ref_project
            WHERE active IS DISTINCT FROM FALSE
            ORDER BY name, id
            """
        )
        return [{"id": int(row[0]), "name": row[1]} for row in cur.fetchall()]


def load_project_teams(conn) -> dict[str, Any]:
    """Читает активные команды с проектами и составом."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, name, team_lead_name, team_lead_login, active, updated_at
            FROM nsi.project_team
            ORDER BY name, id
            """
        )
        teams = []
        for tid, name, lead_name, lead_login, active, updated_at in cur.fetchall():
            if not active:
                continue
            teams.append(
                {
                    "id": tid,
                    "name": name,
                    "team_lead": {
                        "full_name": lead_name or "",
                        "openproject_login": lead_login or "",
                    },
                    "projects": _team_projects(cur, tid),
                    "developers": _team_members(cur, tid, "developer"),
                    "technologists": _team_members(cur, tid, "technologist"),
                    "testers": _team_members(cur, tid, "tester"),
                    "assignments": _team_assignments(cur, tid),
                }
            )
    with conn.cursor() as cur:
        cur.execute("SELECT MAX(updated_at) FROM nsi.project_team")
        row = cur.fetchone()
    updated = row[0] if row and row[0] else datetime.now()
    return {
        "version": 1,
        "updated_at": updated.strftime("%Y-%m-%d"),
        "description": "Справочник проектных команд (PostgreSQL nsi)",
        "teams": teams,
        "available_projects": load_ref_projects(conn),
        "available_persons": load_ref_persons(conn),
    }


def _team_projects(cur, team_id: str) -> list[dict]:
    """Загружает проекты, привязанные к одной проектной команде."""
    cur.execute(
        """
        SELECT p.id, p.name, ptp.active
        FROM nsi.project_team_project ptp
        JOIN nsi.ref_project p ON p.id = ptp.project_id
        WHERE ptp.team_id = %s AND ptp.active
        ORDER BY p.name
        """,
        (team_id,),
    )
    return [{"id": row[0], "name": row[1], "active": bool(row[2])} for row in cur.fetchall()]


def _team_members(cur, team_id: str, role: str) -> list[dict]:
    """Загружает участников команды для указанной роли."""
    cur.execute(
        """
        SELECT person_name, active
        FROM nsi.project_team_member
        WHERE team_id = %s AND role = %s AND active
        ORDER BY person_name
        """,
        (team_id, role),
    )
    return [{"full_name": row[0], "active": bool(row[1])} for row in cur.fetchall()]


def _team_assignments(cur, team_id: str) -> list[dict]:
    """Привязки участников к проектам портфеля."""
    cur.execute(
        """
        SELECT project_id, role, person_name, func_roles, participation_type, active
        FROM nsi.project_team_assignment
        WHERE team_id = %s AND active
        ORDER BY project_id, role, person_name
        """,
        (team_id,),
    )
    rows = []
    for project_id, role, person_name, func_roles, participation_type, active in cur.fetchall():
        roles = [r for r in (func_roles or []) if r]
        rows.append(
            {
                "project_id": int(project_id),
                "role": _json_role(db_role=role),
                "person_name": person_name,
                "func_roles": roles,
                "participation_type": participation_type,
                "active": bool(active),
            }
        )
    return rows


def _json_role(*, db_role: str | None = None, json_role: str | None = None) -> str:
    to_db = {
        "developers": "developer",
        "technologists": "technologist",
        "testers": "tester",
    }
    to_json = {v: k for k, v in to_db.items()}
    if db_role is not None:
        return to_json.get(db_role, db_role)
    if json_role is not None:
        return to_db.get(json_role, json_role)
    return ""


def save_project_teams(conn, data: dict[str, Any]) -> None:
    """Upsert команд, проектов и участников из JSON UI."""
    teams = data.get("teams") or []
    saved_ids = [team.get("id") for team in teams if team.get("id")]
    with conn.cursor() as cur:
        if saved_ids:
            cur.execute(
                """
                UPDATE nsi.project_team
                SET active = FALSE, updated_at = NOW()
                WHERE NOT (id = ANY(%s))
                """,
                (saved_ids,),
            )
        else:
            cur.execute(
                """
                UPDATE nsi.project_team
                SET active = FALSE, updated_at = NOW()
                """
            )
        for team in teams:
            team_id = team.get("id")
            if not team_id:
                continue
            lead = team.get("team_lead") or {}
            lead_name = (lead.get("full_name") or "").strip() or None
            lead_login = (lead.get("openproject_login") or "").strip() or None
            if lead_name and not lead_login:
                cur.execute(
                    "SELECT login FROM nsi.ref_person WHERE full_name = %s ORDER BY last_seen DESC LIMIT 1",
                    (lead_name,),
                )
                row = cur.fetchone()
                if row and row[0]:
                    lead_login = row[0]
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
                    lead_name,
                    lead_login,
                ),
            )
            cur.execute("DELETE FROM nsi.project_team_project WHERE team_id = %s", (team_id,))
            for project in team.get("projects") or []:
                if not project.get("active", True):
                    continue
                pid = project.get("id")
                if pid is None:
                    pname = (project.get("name") or "").strip()
                    if pname:
                        cur.execute(
                            "SELECT id FROM nsi.ref_project WHERE name = %s ORDER BY last_seen DESC LIMIT 1",
                            (pname,),
                        )
                        row = cur.fetchone()
                        pid = int(row[0]) if row else None
                if pid is None:
                    continue
                cur.execute(
                    """
                    INSERT INTO nsi.project_team_project (team_id, project_id, active)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (team_id, project_id) DO UPDATE SET active = EXCLUDED.active
                    """,
                    (team_id, int(pid), bool(project.get("active", True))),
                )
            cur.execute("DELETE FROM nsi.project_team_member WHERE team_id = %s", (team_id,))
            for json_role, db_role in (
                ("developers", "developer"),
                ("technologists", "technologist"),
                ("testers", "tester"),
            ):
                for member in team.get(json_role) or []:
                    name = (member.get("full_name") or "").strip()
                    if not name:
                        continue
                    person_id = None
                    cur.execute(
                        "SELECT id FROM nsi.ref_person WHERE full_name = %s LIMIT 1",
                        (name,),
                    )
                    row = cur.fetchone()
                    if row:
                        person_id = row[0]
                    cur.execute(
                        """
                        INSERT INTO nsi.project_team_member (
                            team_id, role, person_name, person_id, active
                        ) VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (team_id, role, person_name) DO UPDATE SET
                            person_id = EXCLUDED.person_id,
                            active = EXCLUDED.active
                        """,
                        (
                            team_id,
                            db_role,
                            name,
                            person_id,
                            bool(member.get("active", True)),
                        ),
                    )
            _save_team_assignments(cur, team_id, team.get("assignments") or [])


def _save_team_assignments(cur, team_id: str, assignments: list[dict]) -> None:
    cur.execute("DELETE FROM nsi.project_team_assignment WHERE team_id = %s", (team_id,))
    allowed_func = {"front", "back", "dag", "mappings", "devops"}
    allowed_participation = {"primary", "involved"}
    for item in assignments:
        if not item.get("active", True):
            continue
        project_id = item.get("project_id")
        person_name = (item.get("person_name") or "").strip()
        json_role = item.get("role") or ""
        db_role = _json_role(json_role=json_role)
        if project_id is None or not person_name or db_role not in ("developer", "technologist", "tester"):
            continue
        func_roles = [
            r for r in (item.get("func_roles") or []) if r in allowed_func
        ]
        participation_type = item.get("participation_type")
        if participation_type not in allowed_participation:
            participation_type = None
        if db_role != "developer":
            func_roles = []
            participation_type = None
        person_id = None
        cur.execute(
            "SELECT id FROM nsi.ref_person WHERE full_name = %s LIMIT 1",
            (person_name,),
        )
        row = cur.fetchone()
        if row:
            person_id = row[0]
        cur.execute(
            """
            INSERT INTO nsi.project_team_assignment (
                team_id, project_id, role, person_name, person_id,
                func_roles, participation_type, active
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
            ON CONFLICT (team_id, project_id, role, person_name) DO UPDATE SET
                person_id = EXCLUDED.person_id,
                func_roles = EXCLUDED.func_roles,
                participation_type = EXCLUDED.participation_type,
                active = EXCLUDED.active
            """,
            (
                team_id,
                int(project_id),
                db_role,
                person_name,
                person_id,
                func_roles,
                participation_type,
            ),
        )
