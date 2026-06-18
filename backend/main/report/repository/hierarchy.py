# -*- coding: utf-8 -*-
"""SQL-репозиторий дерева оснований / этапов."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from report.hierarchy import build_hierarchy_tree
from report.repository.tasks import load_tasks_for_hierarchy


def fetch_hierarchy_tree(
    conn,
    *,
    mode: str | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
    task_ids: set[int] | None = None,
) -> dict[str, Any]:
    """GET /api/report/common/hierarchy — roots и счётчики структуры."""
    tasks = load_tasks_for_hierarchy(
        conn,
        mode=mode,
        from_dt=from_dt,
        to_dt=to_dt,
        task_ids=task_ids,
    )
    return build_hierarchy_tree(tasks)
