#!/usr/bin/env bash
# ==============================================================================
# Sao luu Production tu dong: PostgreSQL 15 (.sql.gz) + uploads_prod_data (.tar.gz)
# Xoay vong giu toi da BACKUP_RETENTION_COUNT (mac dinh 7) ban gan nhat.
# Tuy chon dong bo sang AWS S3 khi khai bao BACKUP_S3_BUCKET trong .env.prod.
#
# Su dung:
#   ./scripts/backup_prod.sh
#   ENV_FILE=.env.prod BACKUP_DIR=/opt/backups ./scripts/backup_prod.sh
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

if [ ! -f "${ENV_FILE}" ]; then
    echo "[backup] LOI: Khong tim thay tep moi truong '${ENV_FILE}'." >&2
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
BACKUP_DIR="${BACKUP_DIR:-$(read_env_key BACKUP_DIR ./backups)}"
RETENTION_COUNT="${BACKUP_RETENTION_COUNT:-$(read_env_key BACKUP_RETENTION_COUNT 7)}"
BACKUP_S3_BUCKET="${BACKUP_S3_BUCKET:-$(read_env_key BACKUP_S3_BUCKET "")}"

mkdir -p "${BACKUP_DIR}"
TIMESTAMP="$(date -u +%Y%m%d_%H%M%S)"
DB_ARCHIVE="${BACKUP_DIR}/db_${TIMESTAMP}.sql.gz"
UPLOADS_ARCHIVE="${BACKUP_DIR}/uploads_${TIMESTAMP}.tar.gz"
CHECKSUM_FILE="${BACKUP_DIR}/backup_${TIMESTAMP}.sha256"

COMPOSE_ARGS=(--env-file "${ENV_FILE}" -f "${COMPOSE_FILE}")
if [ -n "${COMPOSE_PROJECT_NAME}" ]; then
    COMPOSE_ARGS=(-p "${COMPOSE_PROJECT_NAME}" "${COMPOSE_ARGS[@]}")
fi

echo "[backup] Bat dau sao luu luc ${TIMESTAMP} (UTC)..."

# 1. Sao luu PostgreSQL 15 dang SQL nen gzip (bao gom 14 bang 3NF + 3 Triggers BR-04)
docker compose "${COMPOSE_ARGS[@]}" exec -T db \
    pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --no-owner --no-privileges \
    | gzip -c > "${DB_ARCHIVE}"

if ! gzip -t "${DB_ARCHIVE}"; then
    echo "[backup] LOI: Tep sao luu CSDL bi hong: ${DB_ARCHIVE}" >&2
    rm -f "${DB_ARCHIVE}"
    exit 1
fi
echo "[backup] Da sao luu CSDL -> ${DB_ARCHIVE} ($(du -h "${DB_ARCHIVE}" | cut -f1))"

# 2. Sao luu volume anh thiet bi /app/uploads tu container backend-api
docker compose "${COMPOSE_ARGS[@]}" exec -T backend-api \
    sh -c "tar -czf - -C /app uploads" > "${UPLOADS_ARCHIVE}"

if ! tar -tzf - < "${UPLOADS_ARCHIVE}" >/dev/null 2>&1; then
    echo "[backup] LOI: Tep sao luu uploads bi hong: ${UPLOADS_ARCHIVE}" >&2
    rm -f "${UPLOADS_ARCHIVE}"
    exit 1
fi
echo "[backup] Da sao luu uploads -> ${UPLOADS_ARCHIVE} ($(du -h "${UPLOADS_ARCHIVE}" | cut -f1))"

# 3. Ghi checksum SHA-256 de kiem chung toan ven truoc khi phuc hoi
if command -v sha256sum >/dev/null 2>&1; then
    (cd "${BACKUP_DIR}" && sha256sum "$(basename "${DB_ARCHIVE}")" "$(basename "${UPLOADS_ARCHIVE}")") > "${CHECKSUM_FILE}"
elif command -v shasum >/dev/null 2>&1; then
    (cd "${BACKUP_DIR}" && shasum -a 256 "$(basename "${DB_ARCHIVE}")" "$(basename "${UPLOADS_ARCHIVE}")") > "${CHECKSUM_FILE}"
fi

# 4. Tuy chon dong bo len AWS S3 neu co cau hinh BACKUP_S3_BUCKET
if [ -n "${BACKUP_S3_BUCKET}" ]; then
    if command -v aws >/dev/null 2>&1; then
        S3_PREFIX="s3://${BACKUP_S3_BUCKET%/}/refurbcheck-backups"
        echo "[backup] Dang tai ban sao luu len ${S3_PREFIX}/..."
        aws s3 cp "${DB_ARCHIVE}" "${S3_PREFIX}/$(basename "${DB_ARCHIVE}")" --only-show-errors
        aws s3 cp "${UPLOADS_ARCHIVE}" "${S3_PREFIX}/$(basename "${UPLOADS_ARCHIVE}")" --only-show-errors
        if [ -f "${CHECKSUM_FILE}" ]; then
            aws s3 cp "${CHECKSUM_FILE}" "${S3_PREFIX}/$(basename "${CHECKSUM_FILE}")" --only-show-errors
        fi
        echo "[backup] Dong bo AWS S3 thanh cong."
    else
        echo "[backup] CANH BAO: Da dat BACKUP_S3_BUCKET nhung chua cai awscli; bo qua buoc S3." >&2
    fi
fi

# 5. Xoay vong giu lai dung RETENTION_COUNT ban gan nhat (mac dinh 7)
prune_old_files() {
    local target_dir="$1"
    local glob_name="$2"
    local keep="$3"
    local idx=0
    while IFS= read -r rel_name; do
        [ -n "${rel_name}" ] || continue
        idx=$((idx + 1))
        if [ "${idx}" -gt "${keep}" ]; then
            rm -f "${target_dir}/${rel_name}"
            echo "[backup] Da xoa ban cu: ${target_dir}/${rel_name}"
        fi
    done < <(cd "${target_dir}" && ls -1t ${glob_name} 2>/dev/null || true)
}

prune_old_files "${BACKUP_DIR}" "db_*.sql.gz" "${RETENTION_COUNT}"
prune_old_files "${BACKUP_DIR}" "uploads_*.tar.gz" "${RETENTION_COUNT}"
prune_old_files "${BACKUP_DIR}" "backup_*.sha256" "${RETENTION_COUNT}"

echo "[backup] Hoan tat sao luu Production (giu toi da ${RETENTION_COUNT} ban gan nhat)."
