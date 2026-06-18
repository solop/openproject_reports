# -*- coding: utf-8 -*-
"""Чтение load_open_project_py.zip → bundle для ETL."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any, Optional

from db.config import default_zip_path


def resolve_openproject_zip(path: Optional[Path] = None) -> Path:
    target = path or default_zip_path()
    if not target.exists():
        raise FileNotFoundError(
            f"Не найден архив OpenProject: {target}. "
            "Положите load_open_project_py.zip в папку проекта или запустите load/load.py."
        )
    return target


def load_bundle_from_zip(zip_path: Optional[Path] = None) -> dict[str, Any]:
    zip_path = resolve_openproject_zip(zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        work_packages_payload = json.loads(zf.read("work_packages.json"))
        projects_payload = json.loads(zf.read("projects.json"))
    return {
        "zip_path": zip_path,
        "meta": work_packages_payload.get("meta", {}),
        "work_packages": work_packages_payload.get("work_packages", []),
        "projects": projects_payload.get("projects", []),
    }
