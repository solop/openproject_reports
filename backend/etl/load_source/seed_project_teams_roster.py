# -*- coding: utf-8 -*-
"""Загрузка 6 проектных команд из оргструктуры в nsi.project_team*."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Optional

from db.config import database_url, default_project_root
from db.pg import connect
from report.repository.project_teams import load_ref_persons, load_ref_projects, save_project_teams

# Псевдонимы проектов (как в задании → имя в nsi.ref_project)
PROJECT_ALIASES: dict[str, str] = {
    "ДИСКОН НП": "ДИСКОР НП",
    "ДИСКОР НП": "ДИСКОР НП",
    "ЦБД ППР": "ЦБДППР",
    "ЦБД ГР НП": "АС ЦБДГР НП",
    "ИС ППСД": "СИС ЭФФЕКТ НП",
    "DevOps": "Архитектура, DevOps",
}

# Явное сопоставление фамилий (при неоднозначности или отсутствии в авто-поиске)
PERSON_BY_SURNAME: dict[str, str] = {
    "Андреев": "Роман Игоревич Андреев",
    "Паули": "Петр Петрович Паули",
    "Ильин": "Дмитрий Владимирович  Ильин",
    "Назарьев": "Егор Вячеславович Назарьев",
    "Кучко": "Андрей Викторович Кучко",
    "Пыжова": "Алла Юрьевна Пыжова",
    "Антоненко": "Александр Андреевич Антоненко",
    "Щеглов": "Богдан Андреевич Щеглов",
    "Немерова": "Наталья Николаевна Немерова",
    "Колганова": "Надежда Витальевна Колганова",
    "Жихарь": "Николай Валерьевич Жихарь",
    "Шведов": "Вадим Анатольевич Шведов",
    "Мирошник": "Виктория Олеговна Мирошник",
    "Спирина": "Анастасия Сергеевна Спирина",
    "Игнатенко": "Екатерина Вячеславовна Игнатенко",
    "Щербакова": "Наталья Викторовна Щербакова",
    "Клингер": "Ольга Сергеевна Клингер",
    "Козлецова": "Наталья Владимировна Козлецова",
    "Харитонов": "Александр Владимирович Харитонов",
    "Кошель": "Даниил Дмитриевич Кошель",
    "Никотин": "Дмитрий Петрович Никотин",
    "Орешкин": "Александр Сергеевич Орешкин",
    "Свинцов": "Денис Дмитриевич Свинцов",
    "Шестаков": "Артем Иванович Шестаков",
    "Алферов": "Илья Станиславович Алферов",
    "Захарова": "Вероника Михайловна Захарова",
    "Алешкина": "Ольга Сергеевна Алешкина",
    "Харламова": "Наталья Владимировна Харламова",
    "Муртазина": "Лилия Наилевна Муртазина",
    "Лазарева": "Елена Вячеславовна Лазарева",
    "Березина": "Елизавета Владимировна Березина",
    "Круглова": "Ирина Геннадьевна Круглова",
    "Гресева": "Наталия Александровна Гресева",
    "Ежов": "Кирилл Евгеньевич Ежов",
    "Иванов": "Александр Викторович Иванов",
    "Чистяков": "Антон Вячеславович Чистяков",
    "Смирнова": "Наталья Ивановна Смирнова",
    "Антоневич": "Алина Александровна Антоневич",
    "Бусоргин": "Илья Игоревич Бусоргин",
    "Михайлов": "Олег Вячеславович Михайлов",
    "Лепилина": "Татьяна Борисовна Лепилина",
    "Горюнова": "Виктория Андреевна Горюнова",
    "Шапошникова": "Мария Алексеевна Шапошникова",
    "Титова": "Екатерина Фёдоровна Титова",
    "Кирова": "Екатерина Михайловна Кирова",
    "Слащева": "Елена Александровна Слащёва",
    "Донец": "Никита Романович Донец",
    "Смагина": "Земфира Андреевна Смагина",
    "Воронина": "Наталья Ивановна Воронина",
    "Большаков": "Дмитрий Сергеевич Большаков",
    "Филина": "Ольга Сергеевна Филина",
    "Парамонова": "Светлана Андреевна Парамонова",
    "Батюкин": "Александр Борисович Батюкин",
    "Томилова": "Елена Владимировна Томилова",
    "Харитонова": "Екатерина Леонидовна Харитонова",
    "Пахомчик": "Юлия Евгеньевна Пахомчик",
    "Терентьев": "Дмитрий Денисович Терентьев",
    "Рыбаков": "Сергей Викторович Рыбаков",
    "Нырков": "Степан Андреевич Нырков",
    "Шеламов": "Максим Дмитриевич Шеламов",
    "Пелипец": "Владислав Сергеевич Пелипец",
    "Мантулин": "Михаил Сергеевич Мантулин",
    "Табунщик": "Евгений Сергеевич Табунщик",
}

# Фамилии, отсутствующие в nsi.ref_person
MISSING_SURNAMES = frozenset(
    {
        "Бровцын",
        "Одинцова",
        "Нуйкина",
        "Даукулова",
        "Занин",
        "Миляев",
        "Полторацкая",
    }
)

# Проекты, отсутствующие в nsi.ref_project
MISSING_PROJECTS = frozenset({"IDM"})


def _member(name: str) -> dict[str, Any]:
    return {"full_name": name, "active": True}


def _dev_assignment(
    project_id: int,
    person_name: str,
    *,
    func_roles: list[str] | None = None,
    participation_type: str | None = "primary",
) -> dict[str, Any]:
    return {
        "project_id": project_id,
        "role": "developers",
        "person_name": person_name,
        "func_roles": func_roles or [],
        "participation_type": participation_type,
        "active": True,
    }


def _tech_assignment(project_id: int, person_name: str) -> dict[str, Any]:
    return {
        "project_id": project_id,
        "role": "technologists",
        "person_name": person_name,
        "func_roles": [],
        "participation_type": None,
        "active": True,
    }


def _tester_assignment(project_id: int, person_name: str) -> dict[str, Any]:
    return {
        "project_id": project_id,
        "role": "testers",
        "person_name": person_name,
        "func_roles": [],
        "participation_type": None,
        "active": True,
    }


def resolve_person(surname: str, by_surname: dict[str, list[str]]) -> Optional[str]:
    if surname in MISSING_SURNAMES:
        print(f"  WARN: участник не найден в справочнике: {surname}")
        return None
    if surname in PERSON_BY_SURNAME:
        return PERSON_BY_SURNAME[surname]
    matches = by_surname.get(surname.lower())
    if not matches:
        print(f"  WARN: участник не найден: {surname}")
        return None
    if len(matches) == 1:
        return matches[0]
    print(f"  WARN: неоднозначная фамилия {surname}: {matches}")
    return matches[0]


def resolve_project(name: str, project_by_name: dict[str, int]) -> Optional[int]:
    if name in MISSING_PROJECTS:
        print(f"  WARN: проект не найден в справочнике: {name}")
        return None
    db_name = PROJECT_ALIASES.get(name, name)
    pid = project_by_name.get(db_name)
    if pid is None:
        print(f"  WARN: проект не найден: {name!r} → {db_name!r}")
    return pid


def build_index(persons: list[dict], projects: list[dict]) -> tuple[dict[str, list[str]], dict[str, int]]:
    by_surname: dict[str, list[str]] = {}
    for person in persons:
        full_name = person["full_name"]
        parts = full_name.split()
        if not parts:
            continue
        surname = parts[-1].lower()
        by_surname.setdefault(surname, []).append(full_name)
    project_by_name = {p["name"]: p["id"] for p in projects}
    return by_surname, project_by_name


def _unique(names: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for name in names:
        if name and name not in seen:
            seen.add(name)
            out.append(name)
    return out


def _portfolio(project_names: list[str], project_by_name: dict[str, int]) -> tuple[list[dict], list[int]]:
    projects: list[dict] = []
    ids: list[int] = []
    for name in project_names:
        pid = resolve_project(name, project_by_name)
        if pid is None:
            continue
        db_name = PROJECT_ALIASES.get(name, name)
        projects.append({"id": pid, "name": db_name, "active": True})
        ids.append(pid)
    return projects, ids


def build_teams(by_surname: dict[str, list[str]], project_by_name: dict[str, int]) -> list[dict[str, Any]]:
    p = lambda s: resolve_person(s, by_surname)

    teams: list[dict[str, Any]] = []

    # --- Команда 1 ---
    t1_projects, t1_pids = _portfolio(["ДИСКОН НП", "IDM"], project_by_name)
    t1_devs = _unique(
        [
            n
            for n in [
                p("Паули"),
                p("Ильин"),
                p("Назарьев"),
                p("Кучко"),
                p("Пыжова"),
                p("Бровцын"),
                p("Антоненко"),
                p("Щеглов"),
                p("Немерова"),
                p("Колганова"),
                p("Жихарь"),
                p("Шведов"),
            ]
            if n
        ]
    )
    t1_techs = _unique(
        [
            n
            for n in [
                p("Мирошник"),
                p("Спирина"),
                p("Игнатенко"),
                p("Щербакова"),
                p("Одинцова"),
                p("Клингер"),
                p("Козлецова"),
                p("Нуйкина"),
                p("Даукулова"),
                p("Харитонов"),
            ]
            if n
        ]
    )
    t1_assignments: list[dict] = []
    for pid in t1_pids:
        if p("Паули"):
            t1_assignments.append(_dev_assignment(pid, p("Паули") or "", func_roles=["front"], participation_type="primary"))
        if p("Ильин"):
            t1_assignments.append(_dev_assignment(pid, p("Ильин") or "", func_roles=["front"], participation_type="involved"))
        for surname in ("Назарьев", "Кучко", "Пыжова", "Антоненко", "Бровцын"):
            name = p(surname)
            if name:
                t1_assignments.append(_dev_assignment(pid, name, func_roles=["back"], participation_type="primary"))
        if p("Щеглов"):
            t1_assignments.append(_dev_assignment(pid, p("Щеглов") or "", func_roles=["dag"], participation_type="primary"))
        for surname in ("Немерова", "Колганова", "Жихарь", "Шведов"):
            name = p(surname)
            if name:
                t1_assignments.append(_dev_assignment(pid, name, func_roles=["mappings"], participation_type="primary"))
    diskor_id = resolve_project("ДИСКОН НП", project_by_name)
    idm_id = resolve_project("IDM", project_by_name)
    if diskor_id:
        for surname in ("Мирошник", "Спирина", "Игнатенко", "Щербакова", "Одинцова", "Клингер", "Козлецова", "Нуйкина", "Даукулова"):
            name = p(surname)
            if name:
                t1_assignments.append(_tech_assignment(diskor_id, name))
    if idm_id and p("Харитонов"):
        t1_assignments.append(_tech_assignment(idm_id, p("Харитонов") or ""))

    teams.append(
        {
            "id": "team-1",
            "name": "Проектная команда 1",
            "team_lead": {"full_name": p("Андреев") or "", "openproject_login": ""},
            "projects": t1_projects,
            "developers": [_member(n) for n in t1_devs],
            "technologists": [_member(n) for n in t1_techs],
            "testers": [],
            "assignments": t1_assignments,
        }
    )

    # --- Команда 2 ---
    t2_portfolio = [
        "АБД ПВ НП",
        "АБД ВПП НП",
        "АС УКВ НП",
        "ЦБД ППР",
        "ЦБД ГР НП",
        "АС РПВМС НП",
        "Платформа",
    ]
    t2_projects, t2_pids = _portfolio(t2_portfolio, project_by_name)
    t2_devs = _unique(
        [
            n
            for n in [
                p("Никотин"),
                p("Орешкин"),
                p("Свинцов"),
                p("Шестаков"),
                p("Алферов"),
                p("Захарова"),
            ]
            if n
        ]
    )
    t2_techs = _unique(
        [
            n
            for n in [
                p("Алешкина"),
                p("Харитонов"),
                p("Харламова"),
                p("Муртазина"),
                p("Лазарева"),
                p("Березина"),
                p("Круглова"),
                p("Гресева"),
                p("Ежов"),
                p("Иванов"),
                p("Чистяков"),
                p("Смирнова"),
            ]
            if n
        ]
    )
    t2_testers = _unique([n for n in [p("Занин"), p("Миляев"), p("Антоневич")] if n])
    t2_assignments: list[dict] = []
    for pid in t2_pids:
        if p("Никотин"):
            t2_assignments.append(_dev_assignment(pid, p("Никотин") or "", func_roles=["front"], participation_type="primary"))
        if p("Орешкин"):
            t2_assignments.append(_dev_assignment(pid, p("Орешкин") or "", func_roles=["front"], participation_type="involved"))
        for surname in ("Свинцов", "Шестаков"):
            name = p(surname)
            if name:
                t2_assignments.append(_dev_assignment(pid, name, func_roles=["back"], participation_type="primary"))
        if p("Алферов"):
            t2_assignments.append(
                _dev_assignment(pid, p("Алферов") or "", func_roles=["back", "dag"], participation_type="primary")
            )
        if p("Захарова"):
            t2_assignments.append(
                _dev_assignment(pid, p("Захарова") or "", func_roles=["dag"], participation_type="primary")
            )
        for tester in t2_testers:
            t2_assignments.append(_tester_assignment(pid, tester))

    def add_tech(project_label: str, surnames: list[str]) -> None:
        pid = resolve_project(project_label, project_by_name)
        if not pid:
            return
        for surname in surnames:
            name = p(surname)
            if name:
                t2_assignments.append(_tech_assignment(pid, name))

    add_tech("АБД ПВ НП", ["Алешкина", "Харитонов"])
    add_tech("АБД ВПП НП", ["Харламова", "Муртазина"])
    add_tech("АС УКВ НП", ["Лазарева", "Березина", "Круглова"])
    for cbd in ("ЦБД ППР", "ЦБД ГР НП"):
        add_tech(cbd, ["Гресева", "Ежов", "Иванов", "Чистяков"])
    add_tech("АС РПВМС НП", ["Смирнова", "Харламова", "Муртазина"])
    add_tech("Платформа", ["Харитонов"])

    teams.append(
        {
            "id": "team-2",
            "name": "Проектная команда 2",
            "team_lead": {"full_name": p("Кошель") or "", "openproject_login": ""},
            "projects": t2_projects,
            "developers": [_member(n) for n in t2_devs],
            "technologists": [_member(n) for n in t2_techs],
            "testers": [_member(n) for n in t2_testers],
            "assignments": t2_assignments,
        }
    )

    # --- Команда 3 ---
    t3_projects, t3_pids = _portfolio(["АИСЭВ НП", "EDI НП"], project_by_name)
    t3_devs = _unique(
        [n for n in [p("Орешкин"), p("Паули"), p("Михайлов"), p("Полторацкая"), p("Лепилина")] if n]
    )
    t3_techs = _unique([n for n in [p("Горюнова"), p("Шапошникова"), p("Антоневич"), p("Титова"), p("Кирова"), p("Слащева")] if n])
    t3_assignments: list[dict] = []
    for pid in t3_pids:
        if p("Орешкин"):
            t3_assignments.append(_dev_assignment(pid, p("Орешкин") or "", func_roles=["front"], participation_type="primary"))
        if p("Паули"):
            t3_assignments.append(_dev_assignment(pid, p("Паули") or "", func_roles=["front"], participation_type="involved"))
        for surname in ("Михайлов", "Полторацкая", "Лепилина"):
            name = p(surname)
            if name:
                t3_assignments.append(_dev_assignment(pid, name, func_roles=["back"], participation_type="primary"))
    aisev_id = resolve_project("АИСЭВ НП", project_by_name)
    edi_id = resolve_project("EDI НП", project_by_name)
    if aisev_id:
        for surname in ("Горюнова", "Шапошникова", "Антоневич"):
            name = p(surname)
            if name:
                t3_assignments.append(_tech_assignment(aisev_id, name))
    if edi_id:
        for surname in ("Титова", "Кирова", "Слащева"):
            name = p(surname)
            if name:
                t3_assignments.append(_tech_assignment(edi_id, name))

    teams.append(
        {
            "id": "team-3",
            "name": "Проектная команда 3",
            "team_lead": {"full_name": p("Бусоргин") or "", "openproject_login": ""},
            "projects": t3_projects,
            "developers": [_member(n) for n in t3_devs],
            "technologists": [_member(n) for n in t3_techs],
            "testers": [],
            "assignments": t3_assignments,
        }
    )

    # --- Команда 4 ---
    t4_projects, t4_pids = _portfolio(["АС ПКП НП", "АС ПГВ НП"], project_by_name)
    t4_devs = _unique([n for n in [p("Смагина"), p("Ильин")] if n])
    t4_techs = _unique([n for n in [p("Воронина")] if n])
    t4_assignments: list[dict] = []
    for pid in t4_pids:
        if p("Смагина"):
            t4_assignments.append(_dev_assignment(pid, p("Смагина") or "", func_roles=["front"], participation_type="primary"))
        if p("Ильин"):
            t4_assignments.append(_dev_assignment(pid, p("Ильин") or "", func_roles=["front"], participation_type="involved"))
    for pid in t4_pids:
        if p("Воронина"):
            t4_assignments.append(_tech_assignment(pid, p("Воронина") or ""))

    teams.append(
        {
            "id": "team-4",
            "name": "Проектная команда 4",
            "team_lead": {"full_name": p("Донец") or "", "openproject_login": ""},
            "projects": t4_projects,
            "developers": [_member(n) for n in t4_devs],
            "technologists": [_member(n) for n in t4_techs],
            "testers": [],
            "assignments": t4_assignments,
        }
    )

    # --- Команда 5 ---
    t5_projects, t5_pids = _portfolio(["ИС ППСД"], project_by_name)
    t5_devs = _unique(
        [
            n
            for n in [
                p("Ильин"),
                p("Смагина"),
                p("Большаков"),
                p("Филина"),
                p("Парамонова"),
                p("Батюкин"),
                p("Бусоргин"),
            ]
            if n
        ]
    )
    t5_techs = _unique([n for n in [p("Томилова"), p("Харитонова"), p("Пахомчик"), p("Терентьев")] if n])
    t5_assignments: list[dict] = []
    for pid in t5_pids:
        if p("Ильин"):
            t5_assignments.append(_dev_assignment(pid, p("Ильин") or "", func_roles=["front"], participation_type="primary"))
        if p("Смагина"):
            t5_assignments.append(_dev_assignment(pid, p("Смагина") or "", func_roles=["front"], participation_type="involved"))
        if p("Большаков"):
            t5_assignments.append(_dev_assignment(pid, p("Большаков") or "", func_roles=["front"], participation_type="involved"))
        for surname in ("Филина", "Парамонова", "Батюкин", "Бусоргин"):
            name = p(surname)
            if name:
                t5_assignments.append(_dev_assignment(pid, name, func_roles=["back"], participation_type="primary"))
        for surname in ("Томилова", "Харитонова", "Пахомчик", "Терентьев"):
            name = p(surname)
            if name:
                t5_assignments.append(_tech_assignment(pid, name))

    teams.append(
        {
            "id": "team-5",
            "name": "Проектная команда 5",
            "team_lead": {"full_name": p("Большаков") or "", "openproject_login": ""},
            "projects": t5_projects,
            "developers": [_member(n) for n in t5_devs],
            "technologists": [_member(n) for n in t5_techs],
            "testers": [],
            "assignments": t5_assignments,
        }
    )

    # --- Команда 6 (DevOps) ---
    t6_projects, t6_pids = _portfolio(["DevOps"], project_by_name)
    t6_devs = _unique(
        [n for n in [p("Нырков"), p("Шеламов"), p("Пелипец"), p("Мантулин"), p("Табунщик")] if n]
    )
    t6_techs = _unique([n for n in [p("Харитонов")] if n])
    t6_assignments: list[dict] = []
    for pid in t6_pids:
        for dev in t6_devs:
            t6_assignments.append(_dev_assignment(pid, dev, func_roles=["devops"], participation_type=None))
        if p("Харитонов"):
            t6_assignments.append(_tech_assignment(pid, p("Харитонов") or ""))

    teams.append(
        {
            "id": "team-6",
            "name": "Проектная команда 6",
            "team_lead": {"full_name": p("Рыбаков") or "", "openproject_login": ""},
            "projects": t6_projects,
            "developers": [_member(n) for n in t6_devs],
            "technologists": [_member(n) for n in t6_techs],
            "testers": [],
            "assignments": t6_assignments,
        }
    )

    return teams


def main() -> int:
    conn = connect(database_url())
    try:
        persons = load_ref_persons(conn)
        projects = load_ref_projects(conn)
        by_surname, project_by_name = build_index(persons, projects)
        teams = build_teams(by_surname, project_by_name)
        payload = {
            "version": 1,
            "updated_at": date.today().isoformat(),
            "description": "Справочник проектных команд (6 команд)",
            "teams": teams,
        }
        save_project_teams(conn, payload)
        conn.commit()

        out_path = default_project_root() / "project_teams.json"
        with out_path.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        print(f"Saved: {len(teams)} teams -> DB and {out_path}")
        for team in teams:
            print(
                f"  {team['id']}: проектов {len(team['projects'])}, "
                f"разработчиков {len(team['developers'])}, "
                f"технологов {len(team['technologists'])}, "
                f"тестировщиков {len(team['testers'])}, "
                f"привязок {len(team['assignments'])}"
            )
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
