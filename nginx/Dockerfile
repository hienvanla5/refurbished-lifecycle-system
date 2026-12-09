# Stage 1: Build React Web Dashboard & Public QR Trace SPA with relative API base URL (/)
FROM node:22-alpine AS web-builder

WORKDIR /app

COPY web-frontend/package.json web-frontend/package-lock.json ./
RUN npm ci

ARG VITE_API_BASE_URL=/
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

COPY web-frontend/index.html web-frontend/vite.config.js web-frontend/eslint.config.js ./
COPY web-frontend/public ./public
COPY web-frontend/src ./src

RUN npm run build

# Stage 2: Production Nginx Reverse Proxy (HTTPS SSL, Gzip, Security Headers, Rate Limiting)
FROM nginx:1.27-alpine AS runtime

RUN apk add --no-cache openssl \
    && mkdir -p /etc/nginx/certs /etc/nginx/ssl /etc/nginx/snippets /var/www/certbot

COPY nginx/nginx.conf /etc/nginx/nginx.conf
COPY nginx/snippets/security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY nginx/snippets/proxy-params.conf /etc/nginx/snippets/proxy-params.conf
COPY nginx/conf.d/default.conf /etc/nginx/conf.d/default.conf
COPY nginx/10-ensure-ssl-cert.sh /docker-entrypoint.d/10-ensure-ssl-cert.sh
COPY --from=web-builder /app/dist /usr/share/nginx/html

# Dam bao chuan LF cho entrypoint script tren moi he dieu hanh (Windows/Linux)
RUN sed -i 's/\r$//' /docker-entrypoint.d/10-ensure-ssl-cert.sh \
    && chmod +x /docker-entrypoint.d/10-ensure-ssl-cert.sh

EXPOSE 80 443

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=5 \
    CMD wget --no-check-certificate -qO- https://127.0.0.1/nginx-health >/dev/null || exit 1

CMD ["nginx", "-g", "daemon off;"]
