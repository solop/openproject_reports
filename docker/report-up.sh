#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${SCRIPT_DIR}/_common.sh"

require_docker

if container_exists "${REPORT_CONTAINER}"; then
  echo "Остановка предыдущего ${REPORT_CONTAINER}..."
  docker stop "${REPORT_CONTAINER}" >/dev/null 2>&1 || true
  docker rm "${REPORT_CONTAINER}" >/dev/null 2>&1 || true
fi

echo "Запуск отчёта: http://127.0.0.1:${REPORT_PORT}/"

if [[ -f "${ROOT}/.env" ]]; then
  docker_host_run -d --name "${REPORT_CONTAINER}" \
    --env-file "${ROOT}/.env" \
    -e "POSTGRES_HOST=${DOCKER_DB_HOST}" \
    -e "POSTGRES_PORT=${POSTGRES_PORT}" \
    -e REPORT_HOST=0.0.0.0 \
    -e REPORT_PORT=8765 \
    -p "${REPORT_PORT}:8765" \
    "${IMAGE}"
else
  docker_host_run -d --name "${REPORT_CONTAINER}" \
    -e "POSTGRES_HOST=${DOCKER_DB_HOST}" \
    -e "POSTGRES_PORT=${POSTGRES_PORT}" \
    -e "POSTGRES_DB=${POSTGRES_DB}" \
    -e "POSTGRES_USER=${POSTGRES_USER}" \
    -e "POSTGRES_PASSWORD=${POSTGRES_PASSWORD}" \
    -e REPORT_HOST=0.0.0.0 \
    -e REPORT_PORT=8765 \
    -p "${REPORT_PORT}:8765" \
    "${IMAGE}"
fi

if command -v xdg-open >/dev/null 2>&1; then
  xdg-open "http://127.0.0.1:${REPORT_PORT}/" >/dev/null 2>&1 || true
fi
