# Backend build spec (Python / FastAPI)

Binding contract: `docs/API_CONTRACT.md` section 1 (implement exactly). Section 2 is the AI service you call.
The original brief asked for Go; Go modules cannot be downloaded in the build sandbox, so the user approved **Python (FastAPI)**.
Delete the leftover stub `backend/go.mod` if present.

## Environment
- Python 3.13, PyPI works. Venv `backend/.venv` (git-ignored). No Docker daemon (write Dockerfile/compose; say unverified).
- Local PostgreSQL 16: start with `pg_ctlcluster 16 main start` (running as root). Dev DB `postgres://roadeye:roadeye@localhost:5432/roadeye`, test DB `.../roadeye_test` (role has CREATEDB). DB tests use `TEST_DATABASE_URL`, skip if unset, isolated per test.
- Never fake results.

## Stack
FastAPI + uvicorn, psycopg 3 (`psycopg[binary,pool]`), plain parameterised SQL, pydantic v2 + pydantic-settings, PyJWT, bcrypt, python-multipart, httpx, Pillow, pytest. Pinned requirements. JSON structured logging, request-id middleware.

Layout: `app/main.py`, `config.py`, `db.py` (pool + own migration runner: `migrations/0001_init.sql`..., `schema_migrations`, one transaction per migration, idempotent, advisory lock), `store/` (all SQL), `ai_client.py` (Protocol + httpx impl, injectable), `imagecheck.py`, `routes/*`, `security.py`, `errors.py` (envelope for 404/405/422/unhandled), `seed.py`, `cli.py` (`createuser`, `seed`), `Dockerfile` (python:3.12-slim, non-root, HEALTHCHECK urllib on /api/v1/health), `Makefile`, `README.md`, `tests/`.

## Schema
`users`, `reports`, `detections`, `report_notes`, plus `analyses` (stores each analyze result server-side so saving a report never trusts client-sent detections).
- reports: id, user_id FK SET NULL, image_path, annotated_image_path, image_original_name, image_mime, image_size_bytes, image_width, image_height, damage_category CHECK 5 enums, confidence numeric(5,4) nullable CHECK 0..1, latitude/longitude CHECK ranges, location_description, description, verification_status CHECK default unverified, source CHECK ai_model|ai_demo|manual|seed_demo, created_at, updated_at. Indexes: created_at, category, status, (lat,lng), user_id, source.
- detections: id, report_id FK CASCADE, category, raw_label, confidence, bbox_x/y/w/h CHECK 0..1, is_demo, model_name, model_version, created_at.
- report_notes: id, report_id FK CASCADE, user_id FK SET NULL, body CHECK 1..2000, created_at.
- analyses: uuid PK, user_id, image paths + meta, mode, is_demo, model_name/version, confidence_threshold, processing_ms, result jsonb, consumed_report_id, created_at.
Paths/metadata only, never image bytes.

## Behaviour
- Every contract endpoint, exact shapes, field-level `details`. JWT HS256 (`JWT_SECRET`, `JWT_TTL_HOURS`=24), roles; refuse production start with placeholder/short secret.
- CORS from `CORS_ALLOWED_ORIGINS` (default `http://localhost:5173,http://localhost:3000`); body size limits.
- Upload validation: `MAX_UPLOAD_BYTES` (10 MiB) -> 413; sniff real format via Pillow (jpeg/png/webp else 415), never trust extension/content-type; corrupt -> 400 `invalid_image`; reject >50MP or <32px; random uuid filename; sanitized original name metadata only; confidence 0.05..0.95.
- `/detections/analyze`: validate -> store original in `UPLOAD_DIR` -> POST `AI_SERVICE_URL/v1/detect` (multipart, forward confidence, `AI_TIMEOUT`=60) -> write `<uuid>_annotated.jpg` from base64 -> insert analysis -> contract response with `category_label`. AI unreachable/timeout/503 -> 503 `ai_unavailable`; malformed/5xx -> 502 `ai_error`; AI 400 invalid_image -> 400. Validate AI response (enum categories, 0..1, clamp bbox) else `ai_error`. Delete stored upload on AI failure.
- `POST /reports` per contract (analysis ownership, 409 consumed, derivation of category/confidence, one transaction; source ai_demo vs ai_model).
- List: search (`RE-12`/digits -> id; ILIKE location/description; category label), filters, `include_demo`, whitelisted sort, page_size cap 500, exact totals. `code` = `RE-` + 6-digit id.
- PATCH status reviewer/admin only (+ optional note). DELETE owner/admin, remove files best-effort. Notes endpoint.
- `/dashboard/stats`, `/analytics` via SQL aggregates (generate_series zero-fill, Monday weeks, ~0.01° grid cells, ten 0.1 confidence buckets, `include_demo=false` excludes ai_demo+seed_demo).
- `/health` pings DB + AI (short timeout, ~5s cache), `degraded` if either down, never 5xx because AI is down. `/meta` per contract.
- `/uploads/{file}`: safe static serving (no listing/traversal, nosniff, images only).
- Env: `APP_ENV`, `PORT=8080`, `DATABASE_URL`, `AI_SERVICE_URL=http://localhost:8000`, `UPLOAD_DIR=./uploads`, `MAX_UPLOAD_BYTES`, `JWT_SECRET`, `JWT_TTL_HOURS`, `CORS_ALLOWED_ORIGINS`, `SEED_DEMO_DATA`(false), `DEMO_USER_EMAIL=demo@roadeye.local`, `DEMO_USER_PASSWORD=roadeye-demo`, `MAP_DEFAULT_LAT=37.95`, `MAP_DEFAULT_LNG=58.38`, `MAP_DEFAULT_ZOOM=12`, `DEFAULT_CONFIDENCE=0.25`, `LOG_LEVEL`.
- Seeding (`SEED_DEMO_DATA=true`, idempotent, only if no `seed_demo` rows; at startup): demo admin + ~45 clearly-labelled demonstration reports (`source='seed_demo'`, user_id NULL, no images), deterministic RNG over last ~40 days, within ~4 km of default centre, `location_description` like "Demo Site 07 - Central Ave", pothole/cracks dominant, ~30% verified, few rejected, confidence 0.35–0.97, 1–3 detections each (is_demo, raw_label `demo:<category>`). Never create fake non-demo reports.
- Hourly cleanup of unconsumed analyses older than 24h (and files).

## Tests (pytest, must pass, DB tests executed)
Image validation (valid jpeg/png/webp, wrong type with .jpg name, corrupt, too large, zero-byte, huge dims); migrations twice; report creation (manual, from analysis, ownership, consumed 409, validation); analyze with fake AI client (success, unreachable, timeout, 5xx, malformed, out-of-range, invalid_image); auth/roles; list filter/search/pagination/sort incl. SQL-injection-style input; stats/analytics exact numbers from fixtures; seed idempotency; health with AI down; upload traversal.

## Done criteria
1. venv + pytest green (report executed vs skipped counts).
2. Start real server with `SEED_DEMO_DATA=true`; curl login, meta, health (AI down -> degraded), reports, stats, analytics, create manual report, patch status, delete. If AI service on :8000 is up also test analyze end-to-end. Stop your server after; leave Postgres running.
3. Write Dockerfile, Makefile, backend README, `/home/claude/roadeye/docker-compose.yml` (postgres:16 healthcheck + volume; `ai-service` build ./ai-service with `./ai-service/models:/app/models` + healthcheck /health; `backend` build ./backend, depends_on healthy postgres, env `${VAR:-default}`, `uploads` volume, healthcheck; `frontend` build ./frontend, `3000:80`, depends_on backend) and `/home/claude/roadeye/.env.example` documenting all env vars of all services with safe placeholders. Docker unverified: say so.
4. Final message: concise honest report (implemented/tested with counts, not done, contract deviations — edit contract and list if unavoidable, run commands, gotchas).
