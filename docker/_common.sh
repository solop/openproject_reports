#!/usr/bin/env bash
# Общие переменные и загрузка .env для docker/*.sh

DOCKER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${DOCKER_DIR}/.." && pwd)"

IMAGE="${IMAGE:-gvc-report}"
POSTGRES_CONTAINER="${POSTGRES_CONTAINER:-gvc-postgres}"
REPORT_CONTAINER="${REPORT_CONTAINER:-gvc-report}"
PG_VOLUME="${PG_VOLUME:-gvc_pgdata}"
ETL_VOLUME="${ETL_VOLUME:-gvc_etl_data}"
DOCKER_DB_HOST="${DOCKER_DB_HOST:-host.docker.internal}"

if [[ -f "${ROOT}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${ROOT}/.env"
  set +a
fi

POSTGRES_DB="${POSTGRES_DB:-gvc}"
POSTGRES_USER="${POSTGRES_USER:-gvc}"
POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-gvc}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"
REPORT_PORT="${REPORT_PORT:-8765}"

require_docker() {
  if ! command -v docker >/dev/null 2>&1; then
    echo "ERROR: Docker не найден." >&2
    exit 1
  fi
}

docker_host_run() {
  if [[ "$(uname -s)" == "Linux" ]]; then
    docker run --add-host=host.docker.internal:host-gateway "$@"
  else
    docker run "$@"
  fi
}

container_exists() {
  docker ps -a --format '{{.Names}}' | grep -Fxq "$1"
}

container_running() {
  docker ps --format '{{.Names}}' | grep -Fxq "$1"
}

wait_postgres_ready() {
  echo "Ожидание готовности PostgreSQL..."
  local tries=0
  until docker exec "${POSTGRES_CONTAINER}" pg_isready -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" >/dev/null 2>&1; do
    tries=$((tries + 1))
    if (( tries >= 30 )); then
      echo "ERROR: PostgreSQL не ответил за 60 секунд." >&2
      exit 1
    fi
    sleep 2
  done
  echo "PostgreSQL готов."
}
