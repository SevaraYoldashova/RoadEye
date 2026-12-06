# RoadEye: AI road damage monitoring

RoadEye helps communities find, document, locate and monitor road damage. A user uploads a road photo, a computer-vision model looks for potholes and cracks, the result is drawn on the image, and the report is saved with a map location. Reports then show up on an interactive map and in an analytics dashboard.

> **Every AI result is a preliminary observation that needs human verification.** RoadEye never declares a road dangerous or safe from a model prediction alone.

## Status at a glance (read this first)

| Area | State |
|---|---|
| Frontend (React/TS), backend API, AI service, PostgreSQL schema | Built. Tested natively (see [Testing](#testing)). |
| **Backend language** | **Python (FastAPI), not Go.** The brief asked for Go, but Go modules could not be downloaded in the build environment, so the backend was written in Python against the same REST contract (`docs/API_CONTRACT.md`). A Go port can replace it without touching the frontend or AI service. |
| **Real model weights** | **Not installed or tested here.** Hugging Face was unreachable from the build environment. Without weights the AI service runs in an explicit **demo mode** (see below). The real-weights path is covered by tests that use a randomly initialised model, which checks the plumbing only. |
| **Docker / Compose** | Files are written and `docker compose config` passes, but **no image was built or run** (no Docker daemon in the build environment). Run natively first if Compose gives you trouble. |
| Map tiles | OpenStreetMap tiles need internet access. They could not load in the build environment, so the map's tile layer was not seen rendered; markers, popups and filters were. |

## Problem

Damaged roads, potholes and cracks are often reported late, which is a safety risk for drivers, cyclists and pedestrians. RoadEye shortens that loop: photo, AI-assisted detection, geo-tagged report, human verification, visible trends.

## Features

- **AI Detection**: drag-and-drop upload, confidence threshold, bounding boxes with hover-linked detection list, per-detection confidence, processing time, model name, honest "no damage detected" result, clear error states.
- **Reports**: save an analysis as a report with a map-picked location, search, filter, sort, paginate, open details, add notes, update verification status (reviewer/admin), delete your own test reports.
- **Road Map**: Leaflet + OpenStreetMap, category-specific markers, popups, filters by type and status, detail panel.
- **Dashboard and Analytics**: all figures computed by SQL from the database: totals, reports over time (day/week), category mix, verified vs unverified, geographic clusters, confidence histogram.
- **Demo data, always labelled**: seeded records are marked `DEMO` everywhere, can be excluded with one toggle, and are never presented as real observations.
- **Safety rails**: image validation (real content sniffing, size, dimensions), JWT auth with roles, centralised error envelope, structured logs, health checks.

## Architecture

```mermaid
flowchart LR
  B[Browser<br/>React + Leaflet] -->|/api, /uploads| N[nginx / Vite proxy]
  N --> API[Backend API<br/>FastAPI :8080]
  API -->|SQL| PG[(PostgreSQL 16)]
  API -->|POST /v1/detect| AI[AI service<br/>FastAPI + YOLO :8000]
  API --- FS[(Upload volume<br/>image files)]
  AI --- W[(models/best.pt<br/>mounted weights)]
```

Images live on disk (metadata and paths in PostgreSQL). The browser only talks to the backend; the AI service is internal. The backend stores every analysis server-side, so saving a report never trusts detections sent by the client.

## Technology

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS 3, Lucide icons, Recharts, React Leaflet, TanStack Query
- **Backend:** Python 3.12+, FastAPI, psycopg 3, PyJWT, bcrypt, Pillow
- **AI service:** Python, FastAPI, Ultralytics YOLO, PyTorch, OpenCV/Pillow
- **Database:** PostgreSQL 16 (plain SQL migrations, run automatically at startup)
- **Infra:** Docker, Docker Compose, health checks, environment-based config

## Project structure

```
roadeye/
├── docker-compose.yml
├── .env.example              every variable of every service
├── docs/
│   ├── API_CONTRACT.md       the REST contract all services follow
│   ├── BACKEND_SPEC.md / FRONTEND_SPEC.md   build specs
├── samples/
│   ├── sample_road_synthetic.jpg   synthetic test image (see Demo)
│   └── make_sample.py
├── backend/                  FastAPI API, migrations/, tests/, Dockerfile
├── ai-service/               FastAPI inference service, scripts/download_model.py, tests/, Dockerfile
└── frontend/                 React app, nginx.conf, Dockerfile
```

## Quick start with Docker

```bash
cp .env.example .env          # optional; defaults work
docker compose up --build
```

Open <http://localhost:3000>. Sign in with the demo account (the login page has a **Use demo credentials** button):

- email `demo@roadeye.local`
- password `roadeye-demo`

Compose seeds the demo account and about 45 records labelled **DEMO** (`SEED_DEMO_DATA=true`). Set it to `false` for real deployments and create your own admin with `python -m app.cli createuser`. Change `JWT_SECRET`; with `APP_ENV=production` the backend refuses to start with a weak one.

Without weights the AI service starts in **demo mode** and says so in the UI. To use a real model see [AI model setup](#ai-model-setup).

## Run locally without Docker

You need PostgreSQL 16, Python 3.12+ and Node 20+.

```bash
# 1. database
createuser -P roadeye && createdb -O roadeye roadeye       # password: roadeye (or change DATABASE_URL)

# 2. AI service  (terminal 1)  — installs torch; large download
cd ai-service && python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000

# 3. backend     (terminal 2)
cd backend && make venv
SEED_DEMO_DATA=true JWT_SECRET=change-me-to-a-long-random-string-0123456789 make run   # http://localhost:8080

# 4. frontend    (terminal 3)
cd frontend && npm ci && npm run dev                          # http://localhost:5173
```

The backend applies migrations on startup. The Vite dev server proxies `/api` and `/uploads` to `http://localhost:8080` (override with `VITE_API_PROXY`).

## Environment variables

All variables, with defaults and notes, are in [`.env.example`](.env.example). The important ones:

| Variable | Service | Purpose |
|---|---|---|
| `DATABASE_URL` | backend | PostgreSQL connection string |
| `AI_SERVICE_URL`, `AI_TIMEOUT` | backend | where and how long to call the AI service |
| `JWT_SECRET`, `JWT_TTL_HOURS` | backend | token signing. Must be strong in production |
| `SEED_DEMO_DATA` | backend | seed labelled demo data and demo login |
| `MAX_UPLOAD_BYTES` | backend / AI | upload size limit (default 10 MiB) |
| `CORS_ALLOWED_ORIGINS` | backend | allowed browser origins |
| `MAP_DEFAULT_LAT/LNG/ZOOM` | backend | initial map view |
| `MODEL_PATH`, `MODEL_NAME` | AI | weights file and display name |
| `DEMO_MODE` | AI | `auto` (demo only if weights missing), `true`, `false` (never demo) |
| `CONFIDENCE_THRESHOLD`, `IOU_THRESHOLD`, `IMAGE_SIZE` | AI | inference settings |
| `LABEL_MAP_PATH` | AI | optional JSON overriding the label mapping |

## AI model setup

The target model is [`TamAko783/YOLO26n_RDD_Base`](https://huggingface.co/TamAko783/YOLO26n_RDD_Base) (Hugging Face). From its model card: four classes (`D00 Longitudinal`, `D10 Transverse`, `D20 Alligator`, `D40 Pothole`), trained on the Unified Road Defect Dataset, held-out mAP@50 of 0.635, 5.4 MB. It is licensed **AGPL-3.0**; check the licences of the weights, Ultralytics and the source datasets before any commercial use.

```bash
# on a machine that can reach huggingface.co
cd ai-service
python scripts/download_model.py              # writes models/best.pt, prints size and sha256
MODEL_PATH=models/best.pt MODEL_NAME=YOLO26n_RDD_Base DEMO_MODE=false \
  uvicorn app.main:app --port 8000
# Docker: put best.pt in ai-service/models/, set MODEL_NAME in .env, then `docker compose up --build`
```

How it stays honest:

- The service reads the class names from the **loaded weights** (`model.names`) and maps them to RoadEye categories (`D00` to longitudinal crack, `D10` to transverse, `D20` to alligator, `D40` to pothole, anything else to *Other Road Damage*). `GET :8000/health` lists the labels, the mapping and any unmapped labels. Override with `LABEL_MAP_PATH`.
- The UI shows the model's original label (`raw_label`) next to each detection.
- A general COCO YOLO model is never used as a fallback.
- Weights are Python pickles: only load files from sources you trust.
- Use your own RDD-trained weights by dropping them at `models/best.pt`; no frontend change is needed.

### Demo mode

With no weights (and `DEMO_MODE` not `false`) the AI service returns a small fixed set of **sample detections** (one pothole, one longitudinal crack). In that mode:

- the UI shows a yellow banner on every page and an amber "NOT REAL AI OUTPUT" notice on results;
- the annotated image has "DEMO - sample detections, not real AI output" drawn into its pixels, with dashed `DEMO`-tagged boxes;
- detections are labelled `demo:<category>` and reports saved from them are stored with source `ai_demo` and show a DEMO badge.

Demo mode does not analyse the image, so its boxes will not line up with what is in the photo. That is expected.

## API

Base path `/api/v1`. Full shapes, errors and enumerations are in [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md). Reads are public; writes need `Authorization: Bearer <jwt>`.

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | public | database and AI status (`ok` / `degraded`) |
| GET | `/meta` | public | limits, categories, map defaults, demo credentials when seeded |
| POST | `/auth/login` | public | get a token |
| GET | `/auth/me` | user | current user |
| POST | `/detections/analyze` | user | upload an image (`image`, `confidence`), run detection |
| GET | `/reports` | public | list with `search`, `category`, `status`, `include_demo`, `page`, `page_size`, `sort`, `order` |
| POST | `/reports` | user | create from an `analysis_id` or manually |
| GET | `/reports/{id}` | public | detail with detections and notes |
| PATCH | `/reports/{id}/status` | reviewer/admin | set `unverified` / `verified` / `rejected` (+ optional note) |
| POST | `/reports/{id}/notes` | user | add a note |
| DELETE | `/reports/{id}` | owner/admin | delete a report and its images |
| GET | `/dashboard/stats` | public | totals and chart data |
| GET | `/analytics` | public | category, timeline, verification, geographic, confidence data |
| GET | `/uploads/{file}` | public | stored images |

Example:

```bash
TOKEN=$(curl -s localhost:8080/api/v1/auth/login -H 'content-type: application/json' \
  -d '{"email":"demo@roadeye.local","password":"roadeye-demo"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')
curl -s localhost:8080/api/v1/detections/analyze -H "Authorization: Bearer $TOKEN" \
  -F image=@samples/sample_road_synthetic.jpg -F confidence=0.25
```

## Demo for judges

**Sample image:** `samples/sample_road_synthetic.jpg` is a **synthetic** picture (generated by `samples/make_sample.py`: procedural asphalt with drawn dark shapes). It is not a real road photo and exists only to exercise the pipeline; a real model may detect nothing on it. For meaningful results, use your own road photos.

A five-minute walkthrough:

1. **Overview.** Open the app and sign in with the demo button. Point out the yellow demo-mode banner and the line saying the figures include demonstration reports. Switch off *Include demo data* to show the empty state is real.
2. **AI Detection.** Upload the sample image, run the analysis and show the status, the Original/Annotated toggle, the hoverable boxes, confidence, processing time and the "Requires human verification" line. If real weights are installed, say so and upload a real photo of a pothole. If not, say plainly that this is demo mode.
3. **Save as report.** Click the map to place a location, add a description, save. You land on the new report with its DEMO badge (or a genuine one with real weights).
4. **Report detail.** Change the status to *Verified*, add a note, then delete your test report.
5. **Road Map.** Show markers per category, filters, the detail panel and the "Demonstration location" labelling.
6. **Analytics.** Switch day/week and the date range; point out that every chart comes from database queries.
7. **Settings.** Show the live service status (database, AI mode, model name).

## Testing

```bash
# backend (needs PostgreSQL; the DB at TEST_DATABASE_URL is truncated, use a throwaway one)
cd backend && TEST_DATABASE_URL=postgres://roadeye:roadeye@localhost:5432/roadeye_test make test
# AI service
cd ai-service && . .venv/bin/activate && python -m pytest
# frontend
cd frontend && npm run typecheck && npm test && npm run build
```

Last full run in the build environment: backend **111 passed** (against real PostgreSQL), AI service **112 passed**, frontend **22 passed** with a clean type-check and production build. Coverage includes image validation, report creation and ownership, detection response handling with a fake AI client (unreachable, timeout, 5xx, malformed, out-of-range values), auth and roles, filtering and pagination, exact stats and analytics numbers, seeding, health and path-traversal protection.

End-to-end checks run on the real backend and AI service (demo mode): login, analyze, save, re-save (409), fake image (415), missing token (401), and a browser run through login, overview, detect, save, map, reports, report detail, analytics and settings with no console errors.

## Known limitations

- **Backend is Python, not Go** (see Status).
- **Real model never run here.** Only demo mode and a random-weights plumbing test were exercised. Accuracy on real roads depends on the weights you use; the reference model's mAP@50 is 0.635, so expect misses and false alarms.
- **Docker images unbuilt**, Compose unverified end to end.
- Demo mode returns fixed detections regardless of the image.
- No login rate limiting, refresh tokens, password reset or user-management UI; users come from `python -m app.cli createuser` or the seed. Tokens stay valid until they expire.
- Images are stored on local disk (a volume in Compose), not object storage.
- Categories are limited to what the model's labels support; unmapped labels become *Other Road Damage*.
- Browser geolocation and map tiles need a browser with internet access.
- Error paths 413, 502 and 503 are covered by backend tests but were not clicked through in the browser.

## Future improvements

- Fine-tune or evaluate on local road data and publish metrics; add severity estimation.
- Object storage for images, background processing for large batches, video/dashcam input.
- Road-segment aggregation and de-duplication of reports of the same defect.
- Notifications and workflow for local authorities, exports (CSV/GeoJSON), public API keys.
- Login hardening (rate limits, refresh tokens), user management.
- Optional Go backend port against `docs/API_CONTRACT.md`.
