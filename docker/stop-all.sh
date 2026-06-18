#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${SCRIPT_DIR}/_common.sh"

echo "Остановка контейнеров приложения..."
docker stop "${REPORT_CONTAINER}" "${POSTGRES_CONTAINER}" 2>/dev/null || true
docker rm "${REPORT_CONTAINER}" "${POSTGRES_CONTAINER}" 2>/dev/null || true

echo "Готово."
