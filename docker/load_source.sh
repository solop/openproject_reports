#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${SCRIPT_DIR}/_common.sh"

require_docker

LOCAL_ZIP="${ROOT}/load_open_project_py.zip"
ZIP_IN_CONTAINER="/project/load_open_project_py.zip"

if [[ ! -f "${ROOT}/.env" ]]; then
  echo "ERROR: Создайте .env из .env.example" >&2
  exit 1
fi

if [[ ! -f "${LOCAL_ZIP}" ]]; then
  echo "ERROR: Не найден ${LOCAL_ZIP}" >&2
  echo "Положите load_open_project_py.zip в корень проекта." >&2
  exit 1
fi

echo "load_source: ${LOCAL_ZIP}"
docker_host_run --rm \
  --env-file "${ROOT}/.env" \
  -e "POSTGRES_HOST=${DOCKER_DB_HOST}" \
  -e "POSTGRES_PORT=${POSTGRES_PORT}" \
  -v "${ROOT}:/project:ro" \
  -e "OP_ZIP_PATH=${ZIP_IN_CONTAINER}" \
  "${IMAGE}" python -m etl.load_source "${ZIP_IN_CONTAINER}" "$@"
