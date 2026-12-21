# Cross-platform Makefile (Windows cmd.exe & POSIX sh compatible)
ifeq ($(OS),Windows_NT)
SHELL := cmd.exe
HOST_PY := py
BACKEND_PY := backend\venv\Scripts\python.exe
NPM := npm
GRADLE := android-app\gradlew.bat -p android-app
else
SHELL := /bin/sh
HOST_PY := python3
BACKEND_PY := backend/venv/bin/python
NPM := npm
GRADLE := ./android-app/gradlew -p android-app
endif

API_BASE_URL ?=
ALLOW_LOCAL_RELEASE ?= false
PROD_ENV_FILE ?= .env.prod
PROD_COMPOSE := docker compose --env-file $(PROD_ENV_FILE) -f docker-compose.prod.yml
RELEASE_GRADLE_ARGS :=
ifneq ($(strip $(API_BASE_URL)),)
RELEASE_GRADLE_ARGS += -PapiBaseUrl="$(API_BASE_URL)"
endif
ifeq ($(ALLOW_LOCAL_RELEASE),true)
RELEASE_GRADLE_ARGS += -PallowLocalRelease=true
endif

.PHONY: help up-db up down ssl-cert up-prod up-prod-local down-prod db-seed-prod e2e-prod loadtest eval-ai logs sync-wbs db-migrate db-seed db-seed-full export-openapi validate-specs validate test-be test-web test-android android-keystore build-android-release verify-android-release adb-reverse android-net check

help:
	@echo Targets:
	@echo   make up-db           - Start PostgreSQL container
	@echo   make up              - Build and start local dev Docker Compose services
	@echo   make down            - Stop local dev Docker Compose services
	@echo   make ssl-cert        - Generate local self-signed SSL cert in nginx/certs/ (BE-034)
	@echo   make up-prod         - Start production stack on EC2/Linux with --env-file .env.prod (IMP-16)
	@echo   make up-prod-local   - Generate local self-signed SSL cert and start local prod backup stack (IMP-16)
	@echo   make down-prod       - Stop production stack (docker-compose.prod.yml)
	@echo   make db-seed-prod    - Seed PI 4.2 sample data inside production backend container
	@echo   make e2e-prod        - Run 6 Table 4.1 E2E scenarios against production Nginx HTTPS stack
	@echo   make loadtest        - Run Locust 50 concurrent users load test against http://127.0.0.1:8000
	@echo   make eval-ai         - Run live 12+3 AI evaluation & 5s Fallback suite (AI-012/AI-013)
	@echo   make sync-wbs        - Sync both WBS Excel workbooks into docs/wbs/*.md and docs/wbs/improvement/*.md
	@echo   make export-openapi  - Export docs/specs/openapi.json from FastAPI
	@echo   make validate-specs  - Validate docs/specs/* (JSON/SQL/MD) and synced WBS markdown files
	@echo   make db-migrate      - Run Alembic migrations (alembic upgrade head)
	@echo   make db-seed         - Run backend base seed script (BE-010 + BE-017)
	@echo   make db-seed-full    - Run full PI 4.2 sample data seed (BE-033 + AI-011)
	@echo   make test-be         - Run pytest + ruff check on backend
	@echo   make test-web        - Run eslint + vite build on web-frontend
	@echo   make test-android    - Run Android unit tests + debug APK build
	@echo   make android-keystore  - Generate local PKCS12 release keystore & android-app/keystore.properties (gitignored)
	@echo   make build-android-release API_BASE_URL=https://domain/ - Build signed HTTPS Android release APK (AND-018/AND-020/IMP-15)
	@echo   make verify-android-release - Verify apksigner v2/v3 signature, zipalign, manifest & R8 mapping (AND-020)
	@echo   make adb-reverse     - Forward Android port 8000 (USB / Wireless Debugging) to host Backend
	@echo   make android-net     - Show real PC Wi-Fi LAN URL (incl. non-RFC1918 like 172.172.x.x) and refresh adb reverse
	@echo   make validate        - Sync WBS, export OpenAPI, and validate specs
	@echo   make check           - Run validate + test-web + test-be

up-db:
	docker compose up -d db

up:
	docker compose up -d --build

down:
	docker compose down

ssl-cert:
	$(BACKEND_PY) scripts/generate_ssl_cert.py

up-prod:
	$(PROD_COMPOSE) up -d --build

up-prod-local: ssl-cert
	$(PROD_COMPOSE) up -d --build

down-prod:
	$(PROD_COMPOSE) down

db-seed-prod:
	$(PROD_COMPOSE) exec backend-api python scripts/seed_sample_data.py

e2e-prod:
	$(BACKEND_PY) backend/scripts/run_e2e_table_4_1_prod.py --verify-db-triggers

loadtest:
	$(BACKEND_PY) -c "import pathlib; pathlib.Path('backend/.locust-out').mkdir(parents=True, exist_ok=True)"
	$(BACKEND_PY) -m locust -f backend/scripts/locustfile.py --host http://127.0.0.1:8000 --headless -u 50 -r 10 -t 45s --csv backend/.locust-out/locust --html backend/.locust-out/locust_report.html --only-summary

eval-ai:
	$(BACKEND_PY) backend/scripts/evaluate_ai_assistant.py --mode live --provider gemini --model gemini-3.5-flash-lite --timeout 5.0 --pacing 7.2

logs:
	docker compose logs -f --tail=100

sync-wbs:
	$(HOST_PY) scripts/sync_wbs_to_md.py

export-openapi:
	$(BACKEND_PY) -c "import json, os, sys; sys.path.insert(0, os.path.abspath('backend')); from app.main import app; os.makedirs('docs/specs', exist_ok=True); open('docs/specs/openapi.json', 'w', encoding='utf-8').write(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + '\n'); print('Exported docs/specs/openapi.json successfully')"

validate-specs:
	$(HOST_PY) scripts/validate_specs.py

validate: sync-wbs export-openapi validate-specs

db-migrate:
	$(BACKEND_PY) -c "import os, subprocess, sys; os.path.exists('backend/alembic.ini') or sys.exit('ERROR: backend/alembic.ini not created yet (scheduled BE-009)'); sys.exit(subprocess.call([sys.executable, '-m', 'alembic', 'upgrade', 'head'], cwd='backend'))"

db-seed:
	$(BACKEND_PY) -c "import os, subprocess, sys; target = 'backend/app/db/seed.py' if os.path.exists('backend/app/db/seed.py') else ('backend/scripts/seed.py' if os.path.exists('backend/scripts/seed.py') else None); target or sys.exit('ERROR: Seed script not created yet (scheduled BE-010/BE-017/BE-033)'); sys.exit(subprocess.call([sys.executable, os.path.abspath(target)], cwd='backend'))"

db-seed-full:
	$(BACKEND_PY) backend/scripts/seed_sample_data.py

test-be:
	$(BACKEND_PY) -c "import importlib.util, subprocess, sys; importlib.util.find_spec('pytest') or sys.exit('ERROR: pytest is not installed in backend/venv yet. Install pytest & ruff first.'); rc = subprocess.call([sys.executable, '-m', 'pytest', '-q'], cwd='backend'); rc == 0 or sys.exit(rc); importlib.util.find_spec('ruff') and sys.exit(subprocess.call([sys.executable, '-m', 'ruff', 'check', '.'], cwd='backend')); print('NOTE: ruff not installed yet; pytest passed')"

test-web:
	$(NPM) --prefix web-frontend run lint && $(NPM) --prefix web-frontend run build

test-android:
	$(GRADLE) testDebugUnitTest assembleDebug

android-keystore:
	$(HOST_PY) scripts/generate_android_keystore.py

build-android-release:
	$(GRADLE) assembleRelease $(RELEASE_GRADLE_ARGS)

verify-android-release:
	$(HOST_PY) scripts/verify_android_release_apk.py

adb-reverse:
	adb reverse tcp:8000 tcp:8000 && echo Forwarded Android port 8000 to host 127.0.0.1:8000

android-net:
	$(HOST_PY) -c "import socket, subprocess; s=socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('8.8.8.8',80)); ip=s.getsockname()[0]; s.close(); print(f'PC LAN Backend URL: http://{ip}:8000/'); rc=subprocess.call(['adb','reverse','tcp:8000','tcp:8000']); print('adb reverse OK (127.0.0.1:8000 ready)' if rc==0 else 'No ADB device attached (use PC LAN URL over Wi-Fi)')"

check: validate test-web test-be
