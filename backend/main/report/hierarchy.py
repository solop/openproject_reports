# -*- coding: utf-8 -*-
"""Построение и обогащение иерархии задач отчёта."""

from __future__ import annotations

HIERARCHY_STRUCTURE_TYPES = frozenset({"Основание", "Направление", "Этап", "Функц. задача"})
HIERARCHY_LEAF_TYPES = frozenset({"Задача", "Ошибка"})


def build_hierarchy_tree(all_tasks: list[dict]) -> dict:
    """Строит дерево оснований, направлений, этапов и функциональных задач."""
    children: dict[int, list[dict]] = {}
    for task in all_tasks:
        parent_id = task.get("parent_id")
        if parent_id is None:
            continue
        children.setdefault(int(parent_id), []).append(task)

    def collect_leaf_task_ids(node_id: int) -> list[int]:
        ids: list[int] = []
        for child in children.get(node_id, []):
            if child.get("type") in HIERARCHY_LEAF_TYPES:
                ids.append(int(child["id"]))
            ids.extend(collect_leaf_task_ids(int(child["id"])))
        return ids

    def build_node(task: dict) -> dict:
        node_id = int(task["id"])
        leaf_ids = sorted(set(collect_leaf_task_ids(node_id)))
        structural_children = sorted(
            (
                child
                for child in children.get(node_id, [])
                if child.get("type") in HIERARCHY_STRUCTURE_TYPES
            ),
            key=lambda item: (item.get("subject") or "", item["id"]),
        )
        return {
            "id": node_id,
            "type": task.get("type") or "—",
            "subject": task.get("subject") or "—",
            "status": task.get("status") or "—",
            "priority": task.get("priority") or "—",
            "project": task.get("project") or "—",
            "parent_id": task.get("parent_id"),
            "parent_subject": task.get("parent_subject") or "—",
            "task_count": len(leaf_ids),
            "task_ids": leaf_ids,
            "children": [build_node(child) for child in structural_children],
        }

    roots: list[dict] = []
    for task in all_tasks:
        task_type = task.get("type")
        if task_type == "Основание":
            roots.append(task)
        elif task_type == "Направление" and not task.get("parent_id"):
            roots.append(task)
    roots.sort(key=lambda item: (item.get("project") or "", item.get("subject") or "", item["id"]))

    return {
        "roots": [build_node(root) for root in roots],
        "total_foundations": sum(1 for task in all_tasks if task.get("type") == "Основание"),
        "total_stages": sum(1 for task in all_tasks if task.get("type") == "Этап"),
        "total_functional": sum(1 for task in all_tasks if task.get("type") == "Функц. задача"),
    }
