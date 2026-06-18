# -*- coding: utf-8 -*-
"""Сборка агрегатных строк SQL → JSON API."""

from __future__ import annotations

from typing import Any

from report.domain.person_sort import person_sort_key


def assemble_count_groups(
    rows: list[tuple],
    name_idx: int,
    id_idx: int = 0,
) -> list[dict[str, Any]]:
    counts: dict[str, dict[str, Any]] = {}
    for row in rows:
        name = row[name_idx]
        wp_id = int(row[id_idx])
        counts.setdefault(name, {"count": 0, "task_ids": []})
        counts[name]["count"] += 1
        counts[name]["task_ids"].append(wp_id)
    return [
        {"name": key, "count": value["count"], "task_ids": sorted(set(value["task_ids"]))}
        for key, value in sorted(counts.items(), key=lambda pair: (-pair[1]["count"], pair[0]))
    ]


def cross_tab_status_projects(rows: list[tuple]) -> list[dict[str, Any]]:
    data: dict[str, dict[str, dict[str, Any]]] = {}
    for wp_id, status, project in rows:
        data.setdefault(status, {}).setdefault(project, {"count": 0, "task_ids": []})
        data[status][project]["count"] += 1
        data[status][project]["task_ids"].append(int(wp_id))
    result: list[dict[str, Any]] = []
    for status in sorted(data.keys(), key=lambda item: (-sum(v["count"] for v in data[item].values()), item)):
        projects = []
        total = 0
        for project, info in sorted(data[status].items(), key=lambda pair: (-pair[1]["count"], pair[0])):
            total += info["count"]
            projects.append(
                {
                    "project": project,
                    "count": info["count"],
                    "task_ids": sorted(set(info["task_ids"])),
                }
            )
        result.append({"status": status, "total": total, "projects": projects})
    return result


def debt_blocked_from_rows(rows: list[tuple]) -> dict[str, Any]:
    task_ids = sorted({int(row[0]) for row in rows})
    by_status = assemble_count_groups([(row[0], row[1]) for row in rows], 1)
    by_project = assemble_count_groups([(row[0], row[2]) for row in rows], 1)
    cross_rows = [(row[0], row[1], row[2]) for row in rows]
    return {
        "total": len(task_ids),
        "by_status": by_status,
        "by_project": by_project,
        "by_status_projects": cross_tab_status_projects(cross_rows),
        "task_ids": task_ids,
    }


def assemble_status_stats_rows(
    hits: list[tuple],
    column_ids: list[str],
    *,
    sort_by_name: bool = False,
) -> list[dict[str, Any]]:
    groups: dict[str, dict[str, set[int]]] = {}
    for grp, column_id, wp_id in hits:
        if column_id not in column_ids:
            continue
        group = groups.setdefault(grp, {col: set() for col in column_ids})
        group[column_id].add(int(wp_id))
    rows: list[dict[str, Any]] = []
    for name, cols in groups.items():
        counts = {col: len(cols[col]) for col in column_ids}
        task_ids = {col: sorted(cols[col]) for col in column_ids}
        total = sum(counts.values())
        if total <= 0:
            continue
        rows.append({"name": name, "counts": counts, "task_ids": task_ids, "total": total})
    if sort_by_name:
        rows.sort(key=lambda row: person_sort_key(row["name"]))
    else:
        rows.sort(key=lambda row: (-row["total"], row["name"]))
    return rows
