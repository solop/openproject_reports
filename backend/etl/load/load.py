import requests
import json
import threading
import zipfile
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Dict, Any, Optional, Set, Tuple
from urllib.parse import quote
import logging
from requests.adapters import HTTPAdapter
from requests.auth import HTTPBasicAuth
from urllib3.util.retry import Retry
import urllib3

import sys

_backend = Path(__file__).resolve().parent.parent.parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))

from db.config import (  # noqa: E402
    default_project_root,
    default_zip_path,
    openproject_credentials,
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

LOAD_YEARS = 2
WORKERS = 10
PAGE_SIZE = 500
LOG_EVERY = 50
INCREMENTAL_OVERLAP_HOURS = 1


class OpenProjectHistory:
    """Клиент OpenProject API: проекты, задачи, activities, relations → zip."""

    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        load_years: int = LOAD_YEARS,
        workers: int = WORKERS,
    ):
        """Настраивает подключение и пул HTTP-сессий (по потоку)."""
        self.base_url = base_url.rstrip('/')
        self.username = username
        self.password = password
        self.load_years = load_years
        self.workers = workers
        self.auth = HTTPBasicAuth(username, password)
        self.headers = {
            'Content-Type': 'application/json'
        }
        self._session_local = threading.local()
        self._adapter = HTTPAdapter(
            pool_connections=workers,
            pool_maxsize=workers,
            max_retries=Retry(total=3, backoff_factor=0.3),
        )

    def _create_session(self) -> requests.Session:
        """Создаёт requests.Session с retry и basic auth."""
        session = requests.Session()
        session.auth = self.auth
        session.headers.update(self.headers)
        session.mount('https://', self._adapter)
        session.mount('http://', self._adapter)
        return session

    def _get_session(self) -> requests.Session:
        """Возвращает thread-local сессию для параллельной загрузки."""
        session = getattr(self._session_local, 'session', None)
        if session is None:
            session = self._create_session()
            self._session_local.session = session
        return session

    def _parse_api_datetime(self, value: Optional[str]) -> Optional[datetime]:
        """Парсит ISO-дату из ответа API (суффикс Z → UTC)."""
        if not value:
            return None
        return datetime.fromisoformat(value.replace('Z', '+00:00'))

    def _get_cutoff(self) -> datetime:
        """Нижняя граница createdAt: now − load_years."""
        return datetime.now(timezone.utc) - timedelta(days=365 * self.load_years)

    def _cutoff_iso(self, cutoff: datetime) -> str:
        """Форматирует datetime для фильтров API OpenProject."""
        return cutoff.strftime('%Y-%m-%dT%H:%M:%SZ')

    def _now_iso(self) -> str:
        """Текущий момент в UTC для верхней границы фильтров."""
        return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

    def _is_created_within_period(self, work_package: Dict[str, Any], cutoff: datetime) -> bool:
        """Проверяет, что задача создана не раньше cutoff."""
        created_at = self._parse_api_datetime(work_package.get('createdAt'))
        if created_at is None:
            return True
        return created_at >= cutoff

    def _with_page_size(self, url: str, page_size: int = PAGE_SIZE) -> str:
        """Добавляет pageSize к URL, если ещё не задан."""
        if 'pageSize=' in url:
            return url
        separator = '&' if '?' in url else '?'
        return f"{url}{separator}pageSize={page_size}"

    def _fetch_paginated_elements(
        self,
        url: str,
        quiet: bool = False,
    ) -> Tuple[List[Dict[str, Any]], bool]:
        """Обходит _links.next и собирает все elements коллекции."""
        elements: List[Dict[str, Any]] = []
        url = self._with_page_size(url)
        log = logger.debug if quiet else logger.error
        try:
            response = self._get_session().get(url, verify=False)
            if not response.ok:
                log(
                    f"Ошибка при запросе {url}: HTTP {response.status_code} — {response.text[:500]}"
                )
                return elements, False
            data = response.json()
            elements.extend(data.get('_embedded', {}).get('elements', []))
            while data.get('_links', {}).get('next'):
                next_url = data['_links']['next']['href']
                if next_url.startswith('/'):
                    next_url = f"{self.base_url}{next_url}"
                response = self._get_session().get(next_url, verify=False)
                if not response.ok:
                    log(
                        f"Ошибка при запросе {next_url}: HTTP {response.status_code} — {response.text[:500]}"
                    )
                    return elements, False
                data = response.json()
                elements.extend(data.get('_embedded', {}).get('elements', []))
        except requests.exceptions.RequestException as e:
            log(f"Ошибка при запросе {url}: {e}")
            return elements, False
        return elements, True

    def _build_collection(self, elements: List[Dict[str, Any]], self_href: str) -> Dict[str, Any]:
        """Оборачивает список элементов в HAL Collection."""
        return {
            '_type': 'Collection',
            'total': len(elements),
            'count': len(elements),
            '_embedded': {
                'elements': elements,
            },
            '_links': {
                'self': {
                    'href': self_href,
                },
            },
        }

    def _filters_url(self, path: str, filters: List[Dict[str, Any]]) -> str:
        """Собирает URL с JSON-фильтром OpenProject (?filters=...)."""
        filters_json = quote(json.dumps(filters, separators=(',', ':')))
        return f"{self.base_url}{path}?filters={filters_json}"

    def fetch_project(self, project_id: int) -> Optional[Dict[str, Any]]:
        """GET /api/v3/projects/{id}."""
        url = f"{self.base_url}/api/v3/projects/{project_id}"
        try:
            response = self._get_session().get(url, verify=False)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Ошибка при получении проекта #{project_id}: {e}")
            return None

    def fetch_projects_collection(self) -> Dict[str, Any]:
        """Все доступные проекты."""
        elements, _ = self._fetch_paginated_elements(f"{self.base_url}/api/v3/projects")
        return self._build_collection(elements, '/api/v3/projects')

    def fetch_memberships_collection(self, project_id: int) -> Dict[str, Any]:
        """Участники проекта (memberships)."""
        url = self._filters_url('/api/v3/memberships', [
            {'project': {'operator': '=', 'values': [str(project_id)]}},
        ])
        elements, _ = self._fetch_paginated_elements(url)
        return self._build_collection(elements, f"/api/v3/memberships?project={project_id}")

    def _filter_work_packages_by_cutoff(
        self,
        elements: List[Dict[str, Any]],
        cutoff: datetime,
    ) -> List[Dict[str, Any]]:
        """Клиентская фильтрация списка WP по createdAt >= cutoff."""
        filtered = []
        for element in elements:
            created_at = self._parse_api_datetime(element.get('createdAt'))
            if created_at is not None and created_at < cutoff:
                continue
            if element.get('id') is not None:
                filtered.append(element)
        return filtered

    def _fetch_work_packages_for_project(self, project_id: int, cutoff: datetime) -> List[Dict[str, Any]]:
        """Задачи проекта за период: API-фильтр createdAt, fallback — полный список."""
        project_path = f'/api/v3/projects/{project_id}/work_packages'
        project_url = f"{self.base_url}{project_path}"
        cutoff_iso = self._cutoff_iso(cutoff)
        now_iso = self._now_iso()
        days = str(self.load_years * 365)

        # createdAt: на этом сервере работает >t-; t- всегда пустой; <>d — запасной вариант
        filter_attempts = [
            ('>t-', [{'createdAt': {'operator': '>t-', 'values': [days]}}]),
            ('<>d', [{'createdAt': {'operator': '<>d', 'values': [cutoff_iso, now_iso]}}]),
        ]

        for name, filters in filter_attempts:
            filtered_url = self._filters_url(project_path, filters)
            elements, ok = self._fetch_paginated_elements(filtered_url, quiet=True)
            if not ok:
                logger.info(f"  Фильтр {name}: API отклонил запрос")
                continue
            if not elements:
                logger.info(f"  Фильтр {name}: API вернул 0 задач")
                continue
            filtered = self._filter_work_packages_by_cutoff(elements, cutoff)
            logger.info(
                f"  Фильтр {name}: {len(filtered)} задач за период (API: {len(elements)})"
            )
            if filtered:
                return filtered

        logger.warning(f"  Загружаем все задачи проекта #{project_id}")
        elements, ok = self._fetch_paginated_elements(project_url)
        if not ok:
            logger.error(f"  Не удалось загрузить задачи проекта #{project_id}")
            return []
        filtered = self._filter_work_packages_by_cutoff(elements, cutoff)
        logger.info(
            f"  Без API-фильтра: {len(filtered)} задач за период из {len(elements)} в проекте"
        )
        return filtered

    def _should_include_work_package(
        self,
        work_package: Dict[str, Any],
        cutoff: datetime,
        existing_ids: Set[int],
    ) -> bool:
        """Инкремент: включить обновлённую задачу или уже известную в архиве."""
        work_package_id = work_package.get('id')
        if work_package_id is not None and int(work_package_id) in existing_ids:
            return True
        return self._is_created_within_period(work_package, cutoff)

    def fetch_work_packages_updated_since(
        self,
        since: datetime,
        cutoff: datetime,
        existing_ids: Optional[Set[int]] = None,
    ) -> Tuple[List[Dict[str, Any]], bool]:
        """Задачи с updatedAt >= since (глобальный запрос по API)."""
        existing_ids = existing_ids or set()
        since_iso = self._cutoff_iso(since)
        now_iso = self._now_iso()
        path = '/api/v3/work_packages'
        filter_attempts = [
            ('updatedAt <>d', [{'updatedAt': {'operator': '<>d', 'values': [since_iso, now_iso]}}]),
        ]
        days = str(max(1, int((datetime.now(timezone.utc) - since).total_seconds() // 86400) + 1))
        filter_attempts.append(
            ('updatedAt >t-', [{'updatedAt': {'operator': '>t-', 'values': [days]}}]),
        )

        for name, filters in filter_attempts:
            filtered_url = self._filters_url(path, filters)
            elements, ok = self._fetch_paginated_elements(filtered_url, quiet=True)
            if not ok:
                logger.info(f"  Фильтр {name}: API отклонил запрос")
                continue
            if not elements and name != filter_attempts[-1][0]:
                logger.info(f"  Фильтр {name}: API вернул 0 задач")
                continue
            filtered = [
                element for element in elements
                if self._should_include_work_package(element, cutoff, existing_ids)
            ]
            logger.info(
                f"  Инкремент {name}: {len(filtered)} задач "
                f"(API: {len(elements)}, с {since_iso[:10]})"
            )
            return filtered, True

        logger.warning("  Не удалось получить обновлённые задачи через API-фильтры")
        return [], False

    def refresh_projects_metadata(self, project_ids: List[int]) -> Tuple[List[Dict[str, Any]], List[int]]:
        """Перезагружает project + memberships для списка id (инкремент)."""
        projects = []
        failed_projects = []
        cutoff = self._get_cutoff()

        for idx, project_id in enumerate(project_ids, 1):
            logger.info(f"Обновление проекта #{project_id} ({idx}/{len(project_ids)})")
            project = self.fetch_project(project_id)
            if not project:
                failed_projects.append(project_id)
                continue
            memberships = self.fetch_memberships_collection(project_id)
            projects.append({
                'id': project_id,
                'loaded_at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
                'load_period_from': self._cutoff_iso(cutoff),
                'project': project,
                'memberships': memberships,
            })
        return projects, failed_projects

    def process_incremental(self, existing_payload: Dict[str, Any]) -> Dict[str, Any]:
        """Догружает задачи с updatedAt после последнего exported_at и мержит в архив."""
        existing_tasks = existing_payload.get('work_packages', [])
        existing_by_id = {
            int(record['id']): record
            for record in existing_tasks
            if record.get('id') is not None
        }
        previous_exported_at = self._parse_api_datetime(
            existing_payload.get('meta', {}).get('exported_at')
        )
        if previous_exported_at is None:
            raise ValueError(
                'В load_open_project_py.zip нет meta.exported_at — требуется полная загрузка'
            )

        since = previous_exported_at - timedelta(hours=INCREMENTAL_OVERLAP_HOURS)
        cutoff = self._get_cutoff()
        project_ids = self.get_all_project_ids()
        updated_work_packages, ok = self.fetch_work_packages_updated_since(
            since,
            cutoff,
            set(existing_by_id.keys()),
        )
        if not ok:
            raise RuntimeError('Инкрементальная загрузка не удалась: API не вернул обновлённые задачи')

        updated_ids_before = set(existing_by_id.keys())
        bundles = self.load_work_package_bundles_parallel(
            updated_work_packages,
            cutoff,
            label='incremental',
        )
        for bundle in bundles:
            existing_by_id[int(bundle['id'])] = bundle

        reconcile = self.reconcile_with_openproject(
            set(existing_by_id.keys()),
            project_ids,
            cutoff,
        )
        for wp_id in reconcile.get('deleted_wp_ids') or []:
            existing_by_id.pop(int(wp_id), None)

        projects, failed_projects = self.refresh_projects_metadata(project_ids)
        new_task_ids = [b['id'] for b in bundles if b['id'] not in updated_ids_before]

        logger.info(
            f"Инкремент: обновлено {len(bundles)} задач, "
            f"новых {len(new_task_ids)}, всего в архиве {len(existing_by_id)}"
        )

        return {
            'projects': projects,
            'tasks': list(existing_by_id.values()),
            'failed_projects': failed_projects,
            'incremental': {
                'since': self._cutoff_iso(since),
                'previous_exported_at': existing_payload.get('meta', {}).get('exported_at'),
                'tasks_checked': len(updated_work_packages),
                'tasks_updated': len(bundles),
                'tasks_added': len(new_task_ids),
            },
            'reconcile': reconcile,
        }

    def collect_op_work_package_ids(
        self,
        project_ids: List[int],
        cutoff: datetime,
    ) -> Set[int]:
        """Все id WP в OP по проектам (тот же охват createdAt, что и полная загрузка)."""
        op_ids: Set[int] = set()
        for project_id in project_ids:
            for wp in self._fetch_work_packages_for_project(project_id, cutoff):
                wp_id = wp.get('id')
                if wp_id is not None:
                    op_ids.add(int(wp_id))
        return op_ids

    def work_package_exists(self, wp_id: int) -> Optional[bool]:
        """True — есть в OP; False — 404; None — не удалось проверить."""
        url = f"{self.base_url}/api/v3/work_packages/{wp_id}"
        try:
            response = self._get_session().get(url, verify=False)
            if response.status_code == 404:
                return False
            if response.ok:
                return True
            logger.warning(f"  reconcile WP #{wp_id}: HTTP {response.status_code}")
            return None
        except requests.exceptions.RequestException as exc:
            logger.warning(f"  reconcile WP #{wp_id}: {exc}")
            return None

    def confirm_deleted_work_packages(self, candidate_ids: Set[int]) -> Set[int]:
        """Подтверждает удаление: id есть в архиве, но GET /work_packages/{id} → 404."""
        if not candidate_ids:
            return set()
        deleted: Set[int] = set()
        total = len(candidate_ids)
        done = 0
        with ThreadPoolExecutor(max_workers=self.workers) as executor:
            futures = {
                executor.submit(self.work_package_exists, wp_id): wp_id
                for wp_id in candidate_ids
            }
            for future in as_completed(futures):
                wp_id = futures[future]
                done += 1
                try:
                    exists = future.result()
                    if exists is False:
                        deleted.add(wp_id)
                except Exception as exc:
                    logger.error(f"  reconcile WP #{wp_id}: {exc}")
                if done == 1 or done % LOG_EVERY == 0 or done == total:
                    logger.info(f"    Reconcile probe: {done}/{total}")
        return deleted

    def reconcile_with_openproject(
        self,
        archive_ids: Set[int],
        project_ids: List[int],
        cutoff: datetime,
    ) -> Dict[str, Any]:
        """Сверка id архива с OP; удалённые из OP убираются из результата и meta."""
        logger.info(f"  Reconcile: сверка {len(archive_ids)} id архива с OpenProject...")
        op_ids = self.collect_op_work_package_ids(project_ids, cutoff)
        maybe_deleted = archive_ids - op_ids
        confirmed = self.confirm_deleted_work_packages(maybe_deleted)
        logger.info(
            f"  Reconcile: OP {len(op_ids)} id, кандидаты {len(maybe_deleted)}, "
            f"удалено из архива {len(confirmed)}"
        )
        return {
            'at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
            'deleted_wp_ids': sorted(confirmed),
            'deleted_count': len(confirmed),
            'op_wp_ids_count': len(op_ids),
            'archive_wp_ids_count': len(archive_ids),
            'candidates_count': len(maybe_deleted),
        }

    def fetch_activities_collection(self, work_package_id: int) -> Dict[str, Any]:
        """Журнал изменений задачи."""
        url = f"{self.base_url}/api/v3/work_packages/{work_package_id}/activities"
        elements, _ = self._fetch_paginated_elements(url)
        return self._build_collection(elements, f"/api/v3/work_packages/{work_package_id}/activities")

    def fetch_relations_collection(self, work_package_id: int) -> Dict[str, Any]:
        """Связи задачи (relations)."""
        url = f"{self.base_url}/api/v3/work_packages/{work_package_id}/relations"
        elements, _ = self._fetch_paginated_elements(url)
        return self._build_collection(elements, f"/api/v3/work_packages/{work_package_id}/relations")

    def _build_full_task_record(
        self,
        work_package: Dict[str, Any],
        activities_collection: Dict[str, Any],
        relations_collection: Dict[str, Any],
        cutoff: datetime,
    ) -> Dict[str, Any]:
        """Собирает запись задачи для work_packages.json в zip."""
        work_package_id = work_package.get('id')
        project_link = work_package.get('_links', {}).get('project', {})
        return {
            'id': work_package_id,
            'project_id': self._project_id_from_link(project_link),
            'loaded_at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
            'load_period_from': self._cutoff_iso(cutoff),
            'work_package': work_package,
            'activities': activities_collection,
            'relations': relations_collection,
        }

    def _project_id_from_link(self, project_link: Dict[str, Any]) -> Optional[int]:
        """Извлекает numeric id из HAL _links.project.href."""
        href = project_link.get('href')
        if not href:
            return None
        return int(href.rstrip('/').split('/')[-1])

    def load_work_package_bundle(
        self,
        work_package: Dict[str, Any],
        cutoff: datetime,
    ) -> Optional[Dict[str, Any]]:
        """WP + activities + relations; None если задача вне периода."""
        if not self._is_created_within_period(work_package, cutoff):
            return None

        work_package_id = work_package.get('id')
        if work_package_id is None:
            return None

        activities_collection = self.fetch_activities_collection(work_package_id)
        relations_collection = self.fetch_relations_collection(work_package_id)

        return self._build_full_task_record(
            work_package,
            activities_collection,
            relations_collection,
            cutoff,
        )

    def load_work_package_bundles_parallel(
        self,
        work_packages: List[Dict[str, Any]],
        cutoff: datetime,
        label: str = '',
    ) -> List[Dict[str, Any]]:
        """Параллельная загрузка полных записей задач (ThreadPoolExecutor)."""
        if not work_packages:
            return []

        tasks: List[Dict[str, Any]] = []
        total = len(work_packages)
        done = 0

        with ThreadPoolExecutor(max_workers=self.workers) as executor:
            futures = {
                executor.submit(self.load_work_package_bundle, wp, cutoff): wp.get('id')
                for wp in work_packages
            }
            for future in as_completed(futures):
                wp_id = futures[future]
                done += 1
                try:
                    task_record = future.result()
                    if task_record:
                        tasks.append(task_record)
                except Exception as e:
                    logger.error(f"Ошибка при загрузке задачи #{wp_id}: {e}")
                if done == 1 or done % LOG_EVERY == 0 or done == total:
                    suffix = f" ({label})" if label else ''
                    logger.info(f"    Задачи: {done}/{total}{suffix}")

        return tasks

    def get_all_project_ids(self) -> List[int]:
        """Список id всех проектов в OpenProject."""
        collection = self.fetch_projects_collection()
        elements = collection.get('_embedded', {}).get('elements', [])
        project_ids = []
        for project in elements:
            project_id = project.get('id')
            if project_id is not None:
                project_ids.append(int(project_id))
        logger.info(f"Найдено проектов в OpenProject: {len(project_ids)}")
        return project_ids

    def process_all_projects(self) -> Dict[str, Any]:
        """Полная загрузка: все проекты → все задачи за load_years."""
        project_ids = self.get_all_project_ids()
        if not project_ids:
            logger.warning("Доступные проекты не найдены")
            return {'projects': [], 'tasks': [], 'failed_projects': []}
        return self.process_projects(project_ids)

    def process_projects(self, project_ids: List[int]) -> Dict[str, Any]:
        """Загружает указанные проекты и их задачи с дедупликацией по id."""
        projects = []
        all_tasks: List[Dict[str, Any]] = []
        loaded_task_ids: Set[int] = set()
        failed_projects = []
        cutoff = self._get_cutoff()

        logger.info(
            f"Загрузка проектов: {len(project_ids)} шт., "
            f"параллельных потоков для задач: {self.workers}"
        )

        for idx, project_id in enumerate(project_ids, 1):
            logger.info(f"Обработка проекта #{project_id} ({idx}/{len(project_ids)})")
            project = self.fetch_project(project_id)
            if not project:
                failed_projects.append(project_id)
                continue

            memberships = self.fetch_memberships_collection(project_id)
            work_packages = self._fetch_work_packages_for_project(project_id, cutoff)
            new_work_packages = [
                wp for wp in work_packages
                if wp.get('id') is not None and int(wp['id']) not in loaded_task_ids
            ]

            logger.info(
                f"  Участников: {memberships.get('count', 0)}, "
                f"задач за период: {len(new_work_packages)}"
            )

            if new_work_packages and not new_work_packages[0].get('createdAt'):
                logger.info(
                    f"  В списке задач нет createdAt — дата проверяется только при наличии"
                )

            project_tasks = self.load_work_package_bundles_parallel(
                new_work_packages,
                cutoff,
                label=f"проект #{project_id}",
            )
            if new_work_packages and not project_tasks:
                logger.warning(
                    f"  Проект #{project_id}: найдено {len(new_work_packages)} задач в списке, "
                    f"но ни одна не загружена (проверьте лог ошибок API)"
                )
            for task_record in project_tasks:
                all_tasks.append(task_record)
                loaded_task_ids.add(task_record['id'])

            projects.append({
                'id': project_id,
                'loaded_at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
                'load_period_from': self._cutoff_iso(cutoff),
                'project': project,
                'memberships': memberships,
            })

        logger.info(f"Загружено проектов: {len(projects)}, задач по проектам: {len(all_tasks)}")

        return {
            'projects': projects,
            'tasks': all_tasks,
            'failed_projects': failed_projects,
        }

    def save_bundle_zip(
        self,
        tasks_payload: Dict[str, Any],
        projects_payload: Dict[str, Any],
        zip_filename: str,
    ) -> None:
        """Пишет load_open_project_py.zip (work_packages.json + projects.json)."""
        with zipfile.ZipFile(zip_filename, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                'work_packages.json',
                json.dumps(tasks_payload, ensure_ascii=False, indent=2),
            )
            zf.writestr(
                'projects.json',
                json.dumps(projects_payload, ensure_ascii=False, indent=2),
            )
        logger.info(f"Архив сохранён в {zip_filename}")


def load_existing_payload(zip_path: Path) -> Optional[Dict[str, Any]]:
    if not zip_path.exists():
        return None
    try:
        with zipfile.ZipFile(zip_path) as zf:
            if 'work_packages.json' not in zf.namelist():
                return None
            return json.loads(zf.read('work_packages.json').decode('utf-8'))
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError) as exc:
        logger.warning(f"Не удалось прочитать {zip_path}: {exc}")
        return None


def resolve_load_mode(existing: Optional[Dict[str, Any]]) -> str:
    return 'incremental' if existing else 'full'


def main():
    try:
        openproject_url, username, password = openproject_credentials()
    except RuntimeError as exc:
        print(f"ERROR: {exc}")
        return 1

    bundle_path = default_zip_path()
    project_root = default_project_root()
    os.chdir(project_root)

    existing_payload = load_existing_payload(bundle_path)
    load_mode = resolve_load_mode(existing_payload)

    if load_mode == 'incremental' and not (existing_payload or {}).get('meta', {}).get('exported_at'):
        logger.warning(
            'В %s нет meta.exported_at — выполняется полная загрузка',
            bundle_path.name,
        )
        load_mode = 'full'

    print(f"\n Источники загрузки:")
    print(f"   Проекты: все доступные в OpenProject")
    print(f"   Режим: {load_mode}")
    if load_mode == 'full':
        print(f"   Фильтр задач: createdAt за последние {LOAD_YEARS} года")
    else:
        prev = (existing_payload or {}).get('meta', {}).get('exported_at', '—')
        print(f"   Инкремент с: {prev} (−{INCREMENTAL_OVERLAP_HOURS} ч overlap)")
    print(f"   Параллельная загрузка: {WORKERS} потоков\n")

    try:
        client = OpenProjectHistory(openproject_url, username, password, load_years=LOAD_YEARS)
        cutoff = client._get_cutoff()
        previous_exported_at = None
        incremental_info = None
        reconcile = None

        if load_mode == 'incremental':
            previous_exported_at = existing_payload.get('meta', {}).get('exported_at')
            project_result = client.process_incremental(existing_payload)
            incremental_info = project_result.get('incremental')
            reconcile = project_result.get('reconcile')
        else:
            project_result = client.process_all_projects()

        meta = {
            'exported_at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
            'load_years': LOAD_YEARS,
            'load_period_from': client._cutoff_iso(cutoff),
            'filter_by': 'work_package.createdAt',
            'load_mode': load_mode,
        }
        if previous_exported_at:
            meta['previous_exported_at'] = previous_exported_at
        if incremental_info:
            meta['incremental'] = incremental_info
        reconcile = project_result.get('reconcile')
        if reconcile:
            meta['reconcile'] = reconcile

        all_tasks = project_result['tasks']
        if project_result['projects'] or all_tasks:
            client.save_bundle_zip(
                {'meta': meta, 'work_packages': all_tasks},
                {'meta': meta, 'projects': project_result['projects']},
                str(bundle_path),
            )

        print("\n" + "=" * 60)
        print("СТАТИСТИКА:")
        print(f"  Режим: {load_mode}")
        print(f"  Период (createdAt): с {meta['load_period_from'][:10]}")
        if incremental_info:
            print(f"  Проверено изменений: {incremental_info.get('tasks_checked', 0)}")
            print(f"  Обновлено задач: {incremental_info.get('tasks_updated', 0)}")
            print(f"  Новых задач: {incremental_info.get('tasks_added', 0)}")
        if reconcile:
            print(
                f"  Reconcile: удалено из OP {reconcile.get('deleted_count', 0)} "
                f"(кандидатов {reconcile.get('candidates_count', 0)})"
            )
        members_total = sum(
            p['memberships'].get('count', 0) for p in project_result['projects']
        )
        print(f"  Проектов загружено: {len(project_result['projects'])}")
        print(f"  Участников (memberships): {members_total}")
        print(f"  Задач всего: {len(all_tasks)}")
        print("=" * 60)
        if project_result['projects'] or all_tasks:
            print(f"\n Архив: {bundle_path}")
        if not project_result['projects'] and not all_tasks:
            logger.warning("Данные не найдены")
    except Exception as e:
        logger.error(f"Ошибка при выполнении программы: {e}")
        raise


if __name__ == "__main__":
    main()
