#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${SCRIPT_DIR}/_common.sh"

require_docker

echo "Flyway migrate -> ${DOCKER_DB_HOST}:${POSTGRES_PORT}/${POSTGRES_DB} ..."
docker_host_run --rm \
  -v "${ROOT}/backend/db/migration:/flyway/sql" \
  -e "FLYWAY_URL=jdbc:postgresql://${DOCKER_DB_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}" \
  -e "FLYWAY_USER=${POSTGRES_USER}" \
  -e "FLYWAY_PASSWORD=${POSTGRES_PASSWORD}" \
  -e "FLYWAY_SCHEMAS=source,nsi,report" \
  -e "FLYWAY_LOCATIONS=filesystem:/flyway/sql" \
  -e "FLYWAY_BASELINE_ON_MIGRATE=true" \
  flyway/flyway:10 migrate

echo "Migrations applied."
