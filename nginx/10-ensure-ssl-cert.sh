#!/bin/sh
set -eu

MOUNTED_CERT="/etc/nginx/certs/fullchain.pem"
MOUNTED_KEY="/etc/nginx/certs/privkey.pem"
ACTIVE_DIR="/etc/nginx/ssl"
ACTIVE_CERT="${ACTIVE_DIR}/fullchain.pem"
ACTIVE_KEY="${ACTIVE_DIR}/privkey.pem"

mkdir -p "${ACTIVE_DIR}"

if [ -s "${MOUNTED_CERT}" ] && [ -s "${MOUNTED_KEY}" ]; then
    echo "[nginx-ssl] Using mounted TLS certificate from /etc/nginx/certs"
    cp "${MOUNTED_CERT}" "${ACTIVE_CERT}"
    cp "${MOUNTED_KEY}" "${ACTIVE_KEY}"
    chmod 600 "${ACTIVE_KEY}"
elif [ ! -s "${ACTIVE_CERT}" ] || [ ! -s "${ACTIVE_KEY}" ]; then
    DOMAIN="${DOMAIN_NAME:-localhost}"
    echo "[nginx-ssl] No mounted certificate found; generating self-signed TLS cert for ${DOMAIN}"
    openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
        -keyout "${ACTIVE_KEY}" \
        -out "${ACTIVE_CERT}" \
        -subj "/C=VN/O=Refurbished Device Lifecycle System/CN=${DOMAIN}" \
        -addext "subjectAltName=DNS:${DOMAIN},DNS:localhost,IP:127.0.0.1"
    chmod 600 "${ACTIVE_KEY}"
fi
