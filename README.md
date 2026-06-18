# Отчёт GVC (OpenProject)

Веб-отчёт по данным OpenProject: Angular SPA + Python API + PostgreSQL.

## Архитектура развёртывания

| Компонент | Где работает |
|-----------|--------------|
| PostgreSQL | **На хосте** (не в Docker) |
| Flyway migrate | Docker-контейнер `flyway/flyway` |
| load_source | Docker-образ `gvc-report` |
| report (HTTP) | Docker-образ `gvc-report` |
| load (выгрузка OP) | Docker-образ `gvc-report` (опционально) |

Контейнеры подключаются к PostgreSQL на хосте через `host.docker.internal`  
(на Linux автоматически добавляется `--add-host=host.docker.internal:host-gateway`).

---

## Развёртывание на Linux (инструкция для DevOps)

### 0. Требования

- Docker Engine 20.10+
- PostgreSQL 14+ на том же сервере
- Архив данных `load_open_project_py.zip` (выгрузка OpenProject)
- Порты: `5432` (PostgreSQL), `8765` (отчёт)

### 1. PostgreSQL на хосте

Создайте пользователя и базу (от суперпользователя PostgreSQL):

```sql
CREATE USER solop WITH PASSWORD 'QB26d6Qn';
CREATE DATABASE gvc OWNER solop;
GRANT ALL PRIVILEGES ON DATABASE gvc TO solop;
```

Проверка:

```bash
psql -h 127.0.0.1 -U solop -d gvc -c "SELECT 1"
```

Убедитесь, что PostgreSQL слушает localhost:

```bash
ss -tlnp | grep 5432
```

В `postgresql.conf`: `listen_addresses = 'localhost'` (или `'*'` при необходимости).  
В `pg_hba.conf` — разрешение для локальных подключений.

### 2. Клонирование и конфигурация

```bash
git clone <repo-url> /opt/gvc-report
cd /opt/gvc-report

cp .env.example .env
chmod +x docker/*.sh migrate.sh
```

Отредактируйте `.env`:

```env
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432
POSTGRES_DB=gvc
POSTGRES_USER=solop
POSTGRES_PASSWORD=QB26d6Qn

REPORT_PORT=8765
OP_ZIP_PATH=load_open_project_py.zip
```

> Файл `.env` не коммитится. Пароли — только в `.env` или секретах CI/CD.

Положите архив в корень проекта:

```bash
cp /path/to/load_open_project_py.zip /opt/gvc-report/
```

### 3. Сборка Docker-образа

```bash
./docker/build.sh
```

Собирается образ `gvc-report` (Angular + Python backend).

### 4. Миграции схемы (Flyway)

> База `gvc` должна существовать до миграции (шаг 1).

Применяет SQL из `backend/db/migration/` — схемы `source`, `nsi`, `report`:

```bash
./docker/migrate.sh
```

Или из корня:

```bash
./migrate.sh
```

Flyway подключается к PostgreSQL на хосте:  
`jdbc:postgresql://host.docker.internal:5432/gvc`

### 5. Загрузка данных (load_source)

Читает `load_open_project_py.zip`, заполняет `source.*`, синхронизирует `nsi.*`, пересобирает `report.*`:

```bash
./docker/load_source.sh
```

Режим определяется автоматически по состоянию БД:

| Условие | Действие |
|---------|----------|
| `source.work_package` пуста | полная замена (`TRUNCATE` + загрузка всего архива) |
| в БД уже есть задачи | UPSERT только изменённых WP (`updatedAt` в zip ≥ `updated_at` в БД − 1 ч) |

### 6. Запуск отчёта

```bash
./docker/report-up.sh
```

Откройте в браузере: **http://127.0.0.1:8765/**

Проверка API:

```bash
curl -s http://127.0.0.1:8765/api/report/manifest | head
```

### 7. Остановка

```bash
./docker/report-down.sh
./docker/stop-all.sh
```

---

## Полный алгоритм (чеклист DevOps)

```bash
# 1. PostgreSQL готов (user, database, listen)
psql -h 127.0.0.1 -U solop -d gvc -c "SELECT 1"

# 2. Конфигурация
cd /opt/gvc-report
cp .env.example .env    # заполнить POSTGRES_*
chmod +x docker/*.sh migrate.sh

# 3. Данные
cp /path/to/load_open_project_py.zip .

# 4. Сборка и развёртывание
./docker/build.sh
./docker/migrate.sh
./docker/load_source.sh
./docker/report-up.sh
```

---

## Обновление данных

После получения нового архива:

```bash
cp /path/to/load_open_project_py.zip /opt/gvc-report/
./docker/load_source.sh
./docker/report-down.sh
./docker/report-up.sh
```

Повторный запуск `load_source` без очистки БД подхватит только изменённые work packages.  
Удалённые в OpenProject задачи убираются при `./docker/load.sh` (сверка id с OP → `meta.reconcile` в zip), затем `./docker/load_source.sh` удаляет их из PostgreSQL.

---

## Выгрузка из OpenProject (опционально)

Если нужно получить zip из API OpenProject (на сервере с доступом к OP):

```bash
# в .env задать OPENPROJECT_URL, OPENPROJECT_USERNAME, OPENPROJECT_PASSWORD
./docker/load.sh          # полная, если архива нет; иначе инкремент по updatedAt
./docker/load_source.sh
```

| Этап | Условие | Действие |
|------|---------|----------|
| **load** | архива нет | полная выгрузка за `LOAD_YEARS` |
| **load** | архив есть | инкремент по `meta.exported_at` (−1 ч overlap) |
| **load_source** | БД пуста | полная загрузка |
| **load_source** | в БД есть WP | UPSERT только изменённых WP |
| **load** (инкремент) | reconcile | id из архива сверяются с OP; удалённые → `meta.reconcile.deleted_wp_ids` |
| **load_source** (инкремент) | reconcile | DELETE WP из БД по `meta.reconcile` и по расхождению zip vs БД |

---

## Windows (разработка)

```bat
copy .env.example .env
docker\build.bat
docker\migrate.bat
docker\load_source.bat
docker\report-up.bat
```

Остановка:

```bat
docker\stop-all.bat
```

---

## Скрипты

| Скрипт | Назначение |
|--------|------------|
| `docker/build.sh` / `build.bat` | Сборка образа `gvc-report` |
| `docker/migrate.sh` / `migrate.bat` | Flyway → PostgreSQL на хосте |
| `docker/load.sh` / `load.bat` | OpenProject API → zip |
| `docker/load_source.sh` / `load_source.bat` | zip → PostgreSQL |
| `docker/report-up.sh` / `report-up.bat` | Запуск HTTP-отчёта |
| `docker/report-down.sh` / `report-down.bat` | Остановка отчёта |
| `docker/stop-all.sh` / `stop-all.bat` | Остановка всех контейнеров |
| `docker/postgres-up.sh` | Только для dev: PostgreSQL в Docker |

---

## Переменные окружения (`.env`)

| Переменная | Описание |
|------------|----------|
| `POSTGRES_HOST` | `127.0.0.1` на хосте (в контейнерах → `host.docker.internal`) |
| `POSTGRES_PORT` | Порт PostgreSQL (5432) |
| `POSTGRES_DB` | Имя базы (`gvc`) |
| `POSTGRES_USER` | Пользователь (`solop`) |
| `POSTGRES_PASSWORD` | Пароль |
| `REPORT_PORT` | Порт отчёта (8765) |
| `OP_ZIP_PATH` | Имя zip-архива |
| `OPENPROJECT_*` | Для `docker/load` (выгрузка из API) |

---

## Устранение неполадок

**Flyway: Connection refused**  
PostgreSQL не слушает порт или недоступен с Docker. Проверьте `listen_addresses`, `pg_hba.conf`, firewall.

**Linux: host.docker.internal не резолвится**  
Скрипты добавляют `--add-host=host.docker.internal:host-gateway`. Нужен Docker 20.10+.

**load_source: файл не найден**  
Положите `load_open_project_py.zip` в корень проекта.

**load_source: OutOfMemory / нехватка памяти**  
Увеличьте `work_mem` / `shared_buffers` в PostgreSQL или выполняйте загрузку на сервере с достаточным RAM.  
Типичный архив ~4000 work packages требует несколько GB свободной памяти у PostgreSQL.

**Пустой отчёт**  
Убедитесь, что `load_source` завершился без ошибок и в БД есть данные:

```sql
SELECT COUNT(*) FROM report.task;
```

---

Подробнее о Docker-скриптах: [DOCKER.md](DOCKER.md).
