# RoadEye backend (Python / FastAPI)

REST API for RoadEye, implementing `docs/API_CONTRACT.md` section 1 exactly (the original brief said Go; see the
implementation note in the contract). It talks to the AI service (`AI_SERVICE_URL`, contract section 2) and to PostgreSQL 16.

Stack: FastAPI + uvicorn, psycopg 3 (plain parameterised SQL, no ORM), pydantic v2, PyJWT (HS256), bcrypt, Pillow, httpx.

## Run locally

```bash
make venv                                   # python3 -m venv .venv + pinned requirements
pg_ctlcluster 16 main start                 # or any PostgreSQL 16 you have
SEED_DEMO_DATA=true make run                # API on :8080, migrations applied at startup
curl localhost:8080/api/v1/health
```

Defaults point at `postgres://roadeye:roadeye@localhost:5432/roadeye`; see `../.env.example` for every variable.
Interactive API docs: `http://localhost:8080/api/v1/docs`.

With `SEED_DEMO_DATA=true` the demo admin `demo@roadeye.local` / `roadeye-demo` and 45 reports labelled
`source=seed_demo` ("Demo Site NN - ...", no images, no user) are created once. Nothing else is ever faked.

## Commands

| | |
|---|---|
| `make test` | pytest (sets `TEST_DATABASE_URL` to the local `roadeye_test` database; DB tests **skip** if it is unset/unreachable) |
| `python -m app.cli createuser --email a@b.c --name "A" --role reviewer` | create a user (password prompted) |
| `python -m app.cli seed` | insert demo data (idempotent) |
| `docker compose up --build` (repo root) | whole stack (unverified, see below) |

Migrations are plain SQL in `migrations/NNNN_*.sql`, applied at startup by `app/db.py` (one transaction each, recorded in
`schema_migrations`, guarded by an advisory lock, safe to run repeatedly or from several replicas).

## Behaviour worth knowing

- **Auth**: reads are public, writes need `Authorization: Bearer <jwt>`. Roles `user` < `reviewer` < `admin`; status changes need
  reviewer/admin; delete needs the report owner or admin. Seeded reports have no owner, so only an admin can delete them.
- **Production guard**: `APP_ENV=production` refuses to start with a `JWT_SECRET` that is short (<32), or contains placeholder text.
- **Uploads**: format is sniffed from the bytes (JPEG/PNG/WebP), never from the file name or content type; <32 px or >50 MP rejected;
  random UUID file names; the original name is stored only as sanitised metadata. Oversized bodies get `413` before parsing
  (Content-Length) and while streaming (chunked).
- **Analyses**: `/detections/analyze` stores the validated AI result in `analyses`; `POST /reports` copies detections from there, so a client
  can never submit its own. An analysis belonging to someone else is reported as `404` (not `403`) so ids are not revealed.
  Unsaved analyses and their files are deleted after 24 h (hourly job).
- **Category override**: if the caller picks a `damage_category`, `confidence` is the best AI confidence for *that* category, or `null`
  when the AI did not detect it (a human opinion never inherits an unrelated AI score).
- **AI failures**: unreachable/timeout/503 -> `503 ai_unavailable`; HTTP 5xx, bad JSON, unknown category, confidence outside 0..1 -> `502 ai_error`
  (bbox values are clamped to 0..1). Files stored for a failed analysis are removed. `/health` never 5xxs because the AI is down (`degraded`).
- **Analytics window**: every `/analytics` section covers the last `days` days (UTC, including today); `/dashboard/stats` totals/categories/
  locations are all-time, `over_time` is the last 30 days. `geographic` cells are rounded to 0.01 deg and labelled with the most common location text.
- Logs are JSON on stdout with a `request_id` (also returned as `X-Request-ID`). All timestamps are UTC.

## Layout

```
app/main.py        create_app(), lifespan (migrations, seed, cleanup task)     app/store/      all SQL
app/config.py      settings + production secret guard                          app/routes/     HTTP layer
app/db.py          pool + migration runner                                     app/ai_client.py  Protocol + httpx client + response validation
app/imagecheck.py  upload validation                                           app/seed.py, app/cli.py, app/cleanup.py
migrations/        SQL migrations                                              tests/          pytest (real PostgreSQL, fake AI client)
```

## Not done / caveats

- Docker image and `docker-compose.yml` were written but **not built or run** (no Docker daemon in the build sandbox; `docker compose config` validates).
  `./frontend` has no Dockerfile yet, so the `frontend` service cannot build until one is added.
- No login rate limiting, refresh tokens, password reset or user-management endpoints (users come from `app.cli` / the seed).
- The JWT is stateless: tokens stay valid until expiry (24 h); a deleted user is rejected because the user row is loaded on every request.
- Uploads live on local disk (a volume in compose), not object storage.
