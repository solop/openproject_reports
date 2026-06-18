#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${SCRIPT_DIR}/_common.sh"

require_docker

if [[ ! -f "${ROOT}/.env" ]]; then
  echo "ERROR: Создайте .env из .env.example" >&2
  exit 1
fi

echo "load: OpenProject -> ${ROOT}/load_open_project_py.zip"
docker_host_run --rm \
  --env-file "${ROOT}/.env" \
  -v "${ROOT}:/project" \
  -e "OP_ZIP_PATH=/project/load_open_project_py.zip" \
  "${IMAGE}" python -m etl.load "$@"
