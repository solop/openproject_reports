#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HTTP-сервер отчёта GVC: Angular SPA + SQL-first API из PostgreSQL."""

from __future__ import annotations

import json
import mimetypes
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

BACKEND_DIR = Path(__file__).resolve().parent.parent
MAIN_DIR = BACKEND_DIR / "main"
PROJECT_DIR = BACKEND_DIR.parent
WEB_DIR = PROJECT_DIR / "web" / "browser"
if not WEB_DIR.is_dir():
    WEB_DIR = PROJECT_DIR / "web"

for _path in (BACKEND_DIR, MAIN_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from db.config import database_url, report_host, report_port

HOST = report_host()
PORT = report_port()

from report.services import (  # noqa: E402
    CommonReportService,
    CompletedWorkReportService,
    GapsReportService,
    ManagerReportService,
    ProjectTeamsService,
    RatingsReportService,
    RegressionsReportService,
    RisksReportService,
    SummaryReportService,
)


def parse_query(path: str) -> dict[str, str]:
    if "?" not in path:
        return {}
    from urllib.parse import parse_qs

    qs = parse_qs(path.split("?", 1)[1])
    return {k: v[0] for k, v in qs.items() if v}


COMMON = CommonReportService()
COMPLETED_WORK = CompletedWorkReportService()
MANAGER = ManagerReportService()
SUMMARY = SummaryReportService()
GAPS = GapsReportService()
RISKS = RisksReportService()
RATINGS = RatingsReportService()
REGRESSIONS = RegressionsReportService()
PROJECT_TEAMS = ProjectTeamsService()


class ReportHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


class ReportHTTPRequestHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PROJECT_DIR), **kwargs)

    def do_GET(self) -> None:
        path = unquote(self.path.split("?", 1)[0])
        routes = {
            "/api/report/manifest": self._api_manifest,
            "/api/report/manager": self._api_manager,
            "/api/report/summary": self._api_summary,
            "/api/report/gaps": self._api_gaps,
            "/api/report/risks": self._api_risks,
            "/api/report/ratings": self._api_ratings,
            "/api/report/regressions": self._api_regressions,
            "/api/report/completed-work/projects": self._api_completed_work_projects,
            "/api/report/completed-work/executors": self._api_completed_work_executors,
            "/api/report/common/tasks": self._api_tasks,
            "/api/report/common/structure-tasks": self._api_structure_tasks,
            "/api/report/common/status-history": self._api_status_history,
            "/api/report/common/task-activities": self._api_task_activities,
            "/api/report/common/hierarchy": self._api_hierarchy,
            "/api/report/common/filter-summary": self._api_filter_summary,
            "/api/project-teams": self._api_project_teams_get,
        }
        if path in routes:
            routes[path]()
            return
        if path.startswith("/api/report/common/work-packages/"):
            self._api_work_package_raw(path.rsplit("/", 1)[-1])
            return
        if path.startswith("/api/"):
            self._json_response(
                404,
                {
                    "ok": False,
                    "error": f"Неизвестный API: {path}. Перезапустите report_server.py после обновления кода.",
                },
            )
            return
        if not WEB_DIR.is_dir():
            self.send_error(
                503,
                "Angular frontend not built. Run: cd frontend && npm run build",
            )
            return
        self._serve_spa(path)

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/api/project-teams":
            self._api_project_teams_save()
            return
        self.send_error(404, "Not Found")

    def _serve_spa(self, path: str) -> None:
        rel = path.lstrip("/") or "index.html"
        target = WEB_DIR / rel
        if target.is_file():
            self._serve_path(target)
            return
        self._serve_path(WEB_DIR / "index.html")

    def _serve_path(self, file_path: Path) -> None:
        if not file_path.is_file():
            self.send_error(404, "Not Found")
            return
        content = file_path.read_bytes()
        mime, _ = mimetypes.guess_type(str(file_path))
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _json_response(self, code: int, payload) -> None:
        body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _api_error(self, exc: Exception) -> None:
        if isinstance(exc, ValueError):
            self._json_response(400, {"ok": False, "error": str(exc)})
        else:
            self._json_response(500, {"ok": False, "error": str(exc)})

    def _api_manifest(self) -> None:
        try:
            self._json_response(200, COMMON.get_manifest())
        except Exception as exc:
            self._api_error(exc)

    def _api_manager(self) -> None:
        q = parse_query(self.path)
        try:
            self._json_response(200, MANAGER.get_report(q.get("period", "week")))
        except Exception as exc:
            self._api_error(exc)

    def _api_summary(self) -> None:
        q = parse_query(self.path)
        try:
            self._json_response(
                200,
                SUMMARY.get_section(
                    q.get("section", ""),
                    q.get("mode", "status_changed"),
                    q.get("from", ""),
                    q.get("to", ""),
                ),
            )
        except Exception as exc:
            self._api_error(exc)

    def _api_gaps(self) -> None:
        q = parse_query(self.path)
        try:
            self._json_response(
                200,
                GAPS.get_section(
                    q.get("section", ""),
                    q.get("mode", "status_changed"),
                    q.get("from", ""),
                    q.get("to", ""),
                ),
            )
        except Exception as exc:
            self._api_error(exc)

    def _api_risks(self) -> None:
        q = parse_query(self.path)
        try:
            self._json_response(200, RISKS.get_section(q.get("section", "")))
        except Exception as exc:
            self._api_error(exc)

    def _api_ratings(self) -> None:
        q = parse_query(self.path)
        try:
            self._json_response(
                200,
                RATINGS.get_rating(
                    q.get("role", ""),
                    q.get("mode", "status_changed"),
                    q.get("from", ""),
                    q.get("to", ""),
                ),
            )
        except Exception as exc:
            self._api_error(exc)

    def _api_regressions(self) -> None:
        q = parse_query(self.path)
        try:
            self._json_response(
                200,
                REGRESSIONS.get_section(
                    q.get("role", ""),
                    q.get("mode", "status_changed"),
                    q.get("from", ""),
                    q.get("to", ""),
                ),
            )
        except Exception as exc:
            self._api_error(exc)

    def _api_completed_work_projects(self) -> None:
        try:
            self._json_response(200, COMPLETED_WORK.get_projects_report())
        except Exception as exc:
            self._api_error(exc)

    def _api_completed_work_executors(self) -> None:
        q = self._common_query()
        try:
            self._json_response(
                200,
                COMPLETED_WORK.get_executors_report(
                    q.get("mode", "status_changed"),
                    q.get("from", ""),
                    q.get("to", ""),
                ),
            )
        except Exception as exc:
            self._api_error(exc)

    def _common_query(self) -> dict[str, str]:
        return parse_query(self.path)

    def _api_tasks(self) -> None:
        q = self._common_query()
        try:
            self._json_response(
                200,
                COMMON.get_tasks(
                    q.get("mode", ""),
                    q.get("from", ""),
                    q.get("to", ""),
                    ids=q.get("ids"),
                    parent_id=q.get("parent_id"),
                ),
            )
        except Exception as exc:
            self._api_error(exc)

    def _api_structure_tasks(self) -> None:
        q = self._common_query()
        try:
            self._json_response(
                200,
                COMMON.get_structure_tasks(
                    q.get("mode", ""),
                    q.get("from", ""),
                    q.get("to", ""),
                    ids=q.get("ids"),
                ),
            )
        except Exception as exc:
            self._api_error(exc)

    def _api_status_history(self) -> None:
        q = self._common_query()
        try:
            self._json_response(
                200,
                COMMON.get_status_history(
                    q.get("mode", ""),
                    q.get("from", ""),
                    q.get("to", ""),
                    ids=q.get("ids"),
                ),
            )
        except Exception as exc:
            self._api_error(exc)

    def _api_task_activities(self) -> None:
        q = self._common_query()
        try:
            self._json_response(
                200,
                COMMON.get_task_activities(
                    q.get("mode", ""),
                    q.get("from", ""),
                    q.get("to", ""),
                    ids=q.get("ids"),
                ),
            )
        except Exception as exc:
            self._api_error(exc)

    def _api_hierarchy(self) -> None:
        q = self._common_query()
        try:
            self._json_response(
                200,
                COMMON.get_hierarchy(
                    q.get("mode", ""),
                    q.get("from", ""),
                    q.get("to", ""),
                    ids=q.get("ids"),
                ),
            )
        except Exception as exc:
            self._api_error(exc)

    def _api_filter_summary(self) -> None:
        q = self._common_query()
        try:
            self._json_response(
                200,
                COMMON.get_filter_summary(
                    q.get("mode", "status_changed"),
                    q.get("from", ""),
                    q.get("to", ""),
                ),
            )
        except Exception as exc:
            self._api_error(exc)

    def _api_work_package_raw(self, task_id: str) -> None:
        try:
            self._json_response(200, COMMON.get_work_package_raw(int(task_id)))
        except KeyError:
            self.send_error(404, "Not Found")
        except Exception as exc:
            self._api_error(exc)

    def _api_project_teams_get(self) -> None:
        try:
            self._json_response(200, PROJECT_TEAMS.get_teams())
        except Exception as exc:
            self._api_error(exc)

    def _read_json_body(self) -> tuple[dict | None, str | None]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None, "Invalid Content-Length"
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            return None, f"Некорректный JSON: {exc}"
        if not isinstance(data, dict):
            return None, "Ожидается JSON-объект"
        return data, None

    def _api_project_teams_save(self) -> None:
        data, err = self._read_json_body()
        if err:
            self._json_response(400, {"ok": False, "error": err})
            return
        if "teams" not in data:
            self._json_response(400, {"ok": False, "error": "Ожидается объект с полем teams"})
            return
        try:
            self._json_response(200, PROJECT_TEAMS.save_teams(data))
        except Exception as exc:
            self._api_error(exc)

    def log_message(self, format: str, *args) -> None:
        if args and str(args[0]).startswith(("GET /api/", "POST /api/")):
            sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))


def main() -> None:
    if not WEB_DIR.is_dir():
        print(f"ERROR: Angular frontend not found at {WEB_DIR}")
        print("Build it first: cd frontend && npm run build")
        sys.exit(1)
    server = ReportHTTPServer((HOST, PORT), ReportHTTPRequestHandler)
    print(f"Serving at http://{HOST}:{PORT}/")
    print(f"Frontend: {WEB_DIR.relative_to(PROJECT_DIR)}")
    print(f"Database: {database_url().split('@')[-1]}")
    print("Report API: GET /api/report/{manifest,manager,summary,gaps,risks,regressions,ratings,common/*}")
    print("Teams API: GET/POST /api/project-teams")
    print("Open: http://127.0.0.1:{}/".format(PORT))
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
        server.server_close()


if __name__ == "__main__":
    main()
