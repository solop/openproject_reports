#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Запуск HTTP-сервера отчёта (один экземпляр на порт 8765)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PORT = 8765


def _pids_on_port(port: int) -> list[int]:
    try:
        out = subprocess.check_output(
            ["netstat", "-ano"],
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    pids: set[int] = set()
    suffix = f":{port}"
    for line in out.splitlines():
        if "LISTENING" not in line or suffix not in line:
            continue
        parts = line.split()
        if parts:
            try:
                pids.add(int(parts[-1]))
            except ValueError:
                continue
    return sorted(pids)


def main() -> int:
    me = None
    try:
        import os

        me = os.getpid()
    except Exception:
        pass

    for pid in _pids_on_port(PORT):
        if pid == me:
            continue
        print(f"Останавливаю предыдущий сервер на порту {PORT} (PID {pid})…")
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], check=False)

    sys.path.insert(0, str(ROOT / "backend"))
    sys.path.insert(0, str(ROOT / "backend" / "main"))
    from server import main as run_server

    run_server()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
