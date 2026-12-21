#!/bin/sh
set -eu

DOMAIN="${DOMAIN_NAME:-localhost}"
LE_CERT="/etc/letsencrypt/live/${DOMAIN}/fullchain.pem"
LE_KEY="/etc/letsencrypt/live/${DOMAIN}/privkey.pem"
MOUNTED_CERT="/etc/nginx/certs/fullchain.pem"
MOUNTED_KEY="/etc/nginx/certs/privkey.pem"
ACTIVE_DIR="/etc/nginx/ssl"
ACTIVE_CERT="${ACTIVE_DIR}/fullchain.pem"
ACTIVE_KEY="${ACTIVE_DIR}/privkey.pem"

mkdir -p "${ACTIVE_DIR}"

# Uu tien 1: Symlink truc tiep toi chung chi Let's Encrypt (/etc/letsencrypt/live/<domain>)
# de khi Certbot gia han va chay `nginx -s reload`, Nginx nap chung chi moi ngay lap tuc (IMP-17).
if [ -s "${LE_CERT}" ] && [ -s "${LE_KEY}" ]; then
    echo "[nginx-ssl] Linking Let's Encrypt TLS certificate for ${DOMAIN}"
    ln -sfn "${LE_CERT}" "${ACTIVE_CERT}"
    ln -sfn "${LE_KEY}" "${ACTIVE_KEY}"
# Uu tien 2: Symlink truc tiep toi chung chi gan ngoai /etc/nginx/certs (khong copy tinh)
elif [ -s "${MOUNTED_CERT}" ] && [ -s "${MOUNTED_KEY}" ]; then
    echo "[nginx-ssl] Linking mounted TLS certificate from /etc/nginx/certs"
    ln -sfn "${MOUNTED_CERT}" "${ACTIVE_CERT}"
    ln -sfn "${MOUNTED_KEY}" "${ACTIVE_KEY}"
# Uu tien 3: Tu sinh chung chi self-signed du phong khi test cuc bo hoac truoc khi chay Certbot lan dau
elif [ ! -s "${ACTIVE_CERT}" ] || [ ! -s "${ACTIVE_KEY}" ]; then
    echo "[nginx-ssl] No mounted certificate found; generating self-signed TLS cert for ${DOMAIN}"
    rm -f "${ACTIVE_CERT}" "${ACTIVE_KEY}"
    openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
        -keyout "${ACTIVE_KEY}" \
        -out "${ACTIVE_CERT}" \
        -subj "/C=VN/O=Refurbished Device Lifecycle System/CN=${DOMAIN}" \
        -addext "subjectAltName=DNS:${DOMAIN},DNS:localhost,IP:127.0.0.1"
    chmod 600 "${ACTIVE_KEY}"
fi
