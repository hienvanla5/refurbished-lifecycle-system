#!/usr/bin/env bash
# ==============================================================================
# Phuc hoi du lieu Production tu tep sao luu PostgreSQL (.sql.gz) & uploads (.tar.gz)
#
# Su dung:
#   ./scripts/restore_prod.sh backups/db_20261221_020000.sql.gz [backups/uploads_20261221_020000.tar.gz] [--yes]
# ==============================================================================
set -euo pipefail
export MSYS_NO_PATHCONV=1

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

ENV_FILE="${ENV_FILE:-.env.prod}"
export PROD_ENV_FILE="${ENV_FILE}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-}"

DB_ARCHIVE=""
UPLOADS_ARCHIVE=""
AUTO_CONFIRM="false"

for arg in "$@"; do
    case "${arg}" in
        --yes|-y)
            AUTO_CONFIRM="true"
            ;;
        *.sql.gz)
            DB_ARCHIVE="${arg}"
            ;;
        *.tar.gz|*.tgz)
            UPLOADS_ARCHIVE="${arg}"
            ;;
        *)
            echo "[restore] Tham so khong hop le: ${arg}" >&2
            echo "Cach dung: $0 <db_backup.sql.gz> [uploads_backup.tar.gz] [--yes]" >&2
            exit 1
            ;;
    esac
done

if [ -z "${DB_ARCHIVE}" ] || [ ! -f "${DB_ARCHIVE}" ]; then
    echo "[restore] LOI: Can truyen tep sao luu CSDL .sql.gz hop le." >&2
    echo "Cach dung: $0 <db_backup.sql.gz> [uploads_backup.tar.gz] [--yes]" >&2
    exit 1
fi

if [ -n "${UPLOADS_ARCHIVE}" ] && [ ! -f "${UPLOADS_ARCHIVE}" ]; then
    echo "[restore] LOI: Khong tim thay tep uploads '${UPLOADS_ARCHIVE}'." >&2
    exit 1
fi

if [ ! -f "${ENV_FILE}" ]; then
    echo "[restore] LOI: Khong tim thay tep moi truong '${ENV_FILE}'." >&2
    exit 1
fi

if ! gzip -t "${DB_ARCHIVE}"; then
    echo "[restore] LOI: Tep sao luu CSDL bi hong: ${DB_ARCHIVE}" >&2
    exit 1
fi

if [ -n "${UPLOADS_ARCHIVE}" ] && ! tar -tzf - < "${UPLOADS_ARCHIVE}" >/dev/null 2>&1; then
    echo "[restore] LOI: Tep sao luu uploads bi hong: ${UPLOADS_ARCHIVE}" >&2
    exit 1
fi

read_env_key() {
    local key="$1"
    local default_val="$2"
    local line val
    line="$(grep -E "^[[:space:]]*${key}=" "${ENV_FILE}" | tail -n 1 || true)"
    if [ -z "${line}" ]; then
        printf '%s' "${default_val}"
        return 0
    fi
    val="${line#*=}"
    val="${val%$'\r'}"
    val="${val#\"}"
    val="${val%\"}"
    val="${val#\'}"
    val="${val%\'}"
    printf '%s' "${val}"
}

POSTGRES_USER="${POSTGRES_USER:-$(read_env_key POSTGRES_USER rdl_admin)}"
POSTGRES_DB="${POSTGRES_DB:-$(read_env_key POSTGRES_DB device_lifecycle_db)}"

COMPOSE_ARGS=(--env-file "${ENV_FILE}" -f "${COMPOSE_FILE}")
if [ -n "${COMPOSE_PROJECT_NAME}" ]; then
    COMPOSE_ARGS=(-p "${COMPOSE_PROJECT_NAME}" "${COMPOSE_ARGS[@]}")
fi

if [ "${AUTO_CONFIRM}" != "true" ]; then
    echo "CANH BAO: Thao tac nay se XOA SACH du lieu hien tai trong '${POSTGRES_DB}' va nap lai tu:"
    echo "  - CSDL   : ${DB_ARCHIVE}"
    if [ -n "${UPLOADS_ARCHIVE}" ]; then
        echo "  - Uploads: ${UPLOADS_ARCHIVE}"
    fi
    printf "Nhap 'RESTORE' de xac nhan: "
    read -r answer
    if [ "${answer}" != "RESTORE" ]; then
        echo "[restore] Da huy thao tac phuc hoi."
        exit 0
    fi
fi

echo "[restore] Tam dung backend-api de ngat ket noi CSDL..."
docker compose "${COMPOSE_ARGS[@]}" stop backend-api

echo "[restore] Lam sach schema public va nap lai CSDL '${POSTGRES_DB}'..."
docker compose "${COMPOSE_ARGS[@]}" exec -T db \
    psql -v ON_ERROR_STOP=1 -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" \
    -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"

gzip -dc "${DB_ARCHIVE}" | docker compose "${COMPOSE_ARGS[@]}" exec -T db \
    psql -v ON_ERROR_STOP=1 -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" >/dev/null

echo "[restore] Khoi dong lai backend-api..."
docker compose "${COMPOSE_ARGS[@]}" start backend-api

if [ -n "${UPLOADS_ARCHIVE}" ]; then
    echo "[restore] Phuc hoi tep anh /app/uploads tu ${UPLOADS_ARCHIVE}..."
    docker compose "${COMPOSE_ARGS[@]}" exec -T backend-api \
        sh -c "rm -rf /app/uploads/* && tar -xzf - -C /app" < "${UPLOADS_ARCHIVE}"
fi

echo "[restore] Kiem tra suc khoe API sau phuc hoi..."
for _ in 1 2 3 4 5 6 7 8 9 10; do
    if docker compose "${COMPOSE_ARGS[@]}" exec -T backend-api \
        python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health?check_db=true', timeout=3).read()" >/dev/null 2>&1; then
        echo "[restore] Phuc hoi hoan tat — Backend & PostgreSQL hoat dong on dinh."
        exit 0
    fi
    sleep 2
done

echo "[restore] CANH BAO: Da nap xong du lieu nhung healthcheck backend-api chua san sang; kiem tra 'docker compose logs backend-api'." >&2
exit 1
