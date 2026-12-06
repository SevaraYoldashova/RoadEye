# Frontend build spec (React + TypeScript)

Binding contract: `docs/API_CONTRACT.md` (backend is Python/FastAPI but serves the identical contract). Only relative URLs (`/api/v1/...`, `/uploads/...`).
Inspect what already exists in `frontend/` and build on it.

## Stack
React 18.3 + TS strict + Vite + Tailwind 3.4 + lucide-react + recharts 2.x + leaflet 1.9 + react-leaflet 4.2.1 (OSM tiles + attribution) + react-router-dom 6 + @tanstack/react-query 5 + vitest + @fontsource/inter. Vite dev server 5173 proxying `/api` and `/uploads` to `process.env.VITE_API_PROXY || http://localhost:8080`.

## Design
Light smart-city commercial product: contract section 3 tokens, tight type hierarchy, tabular numerals, thoughtful empty states, restrained motion (prefers-reduced-motion), no fake data, no heavy gradients. Responsive (sidebar >= lg, drawer below). Accessible (landmarks, focus rings, labels, aria-live on analysis status). `frontend-design` skill may help.

Layout: sidebar (Overview, AI Detection, Road Map, Reports, Analytics, Settings) + top bar (logo + "RoadEye", global search -> `/reports?search=`, notification bell, profile menu login/logout + role). Bell shows ONLY real info: `/health` notices (AI demo/unavailable, DB down) and count of unverified reports; empty state otherwise. Slim banner when `/health` `services.ai.mode == "demo"` ("Demo mode: AI detections are sample output, not real model inference.") or AI unavailable.

## Pages
1. Login `/login`: `/auth/login`, token in localStorage, "Use demo credentials" fills form if `/meta.demo.demo_credentials` (never auto-login); redirect back after login; global 401 handling.
2. Overview `/`: 4 cards (Total Reports, Detected Potholes, Detected Cracks, Verified Reports) from `/dashboard/stats`; charts: over time, category donut+legend, by location (horizontal bars); recent-reports table (code, category chip, location, date, confidence, status badge, DEMO badge), server-side filters (category, status, search) + pagination; "Include demo data" toggle with note from `totals.demo_reports`; real empty states.
3. AI Detection `/detect` (flagship): accessible drag-drop + picker, client validation from `/meta.limits`, preview, confidence slider (meta min/max/default, persisted), "Run AI analysis", states idle/analysing (indeterminate progress + timer)/done/error with aria-live, multipart POST `/detections/analyze` (`image`, `confidence`). Results: Original/Annotated toggle + hoverable client-side bbox overlay from normalised `bbox`, rows (category chip, raw label, confidence bar+%), summary (count, model, threshold, processing_ms, mode badge), always-visible `disclaimer`, prominent amber DEMO notice when `is_demo`/`notice` (never styled as genuine success), calm "No damage detected above the threshold" (never say road is safe), clear error messages per code (413, 415, 400, 502, 503 + retry). "Save as report" panel: Leaflet picker (click to place draggable marker, "Use my location" with graceful denial, manual lat/lng synced), location description, description, category override (required only if no detections), POST `/reports` with `analysis_id` -> navigate to report. Handle not-logged-in, 409, inline validation details.
4. Road Map `/map`: full-height Leaflet, `/reports?page_size=500`; category-coloured div-icon markers with distinct glyphs, popups + "View details"; filters (category, status, include demo) with counts; legend; "fit to reports"; right detail panel on select; demo markers dashed ring + "Demonstration location"; zero reports centres on `/meta.map.default_center`.
5. Reports `/reports`: searchable/filterable/sortable table, server pagination, URL-synced params, row -> detail; "New manual report" modal (picker, category required, no image) for logged-in users.
6. Report detail `/reports/:id`: image + annotated toggle with bbox overlay, detections table, metadata, small map, status update (reviewer/admin only; explain why disabled), notes + add-note, delete with confirm (owner/admin), loading/404/error states.
7. Analytics `/analytics`: category distribution; per day/week with 7/30/90 range + granularity; verified/unverified/rejected; geographic bubble map + ranked list; confidence histogram; include-demo toggle + "Includes demonstration data" chip.
8. Settings `/settings`: only working settings — default confidence, default include-demo, live service status (`/health`), limits from `/meta`, account + logout.

Cross-cutting: typed API client with envelope parsing, auth header, 401 handling; skeletons; error boundaries; inline error cards with Retry; small custom toasts; DEMO badges wherever demo records appear; no `any`; no console errors.

## Deliverables
- Scripts: dev, build (`tsc -b && vite build`), preview, typecheck, test.
- `Dockerfile` (node build -> nginx:alpine), `nginx.conf` (SPA fallback; proxy `/api/` + `/uploads/` to `http://backend:8080`; `client_max_body_size 12m`; 90s timeouts; `/healthz` 200 `ok`; gzip; security headers + CSP allowing `https://*.tile.openstreetmap.org` + data: images), `.dockerignore`, short README. Docker unverified: say so.
- MUST verify: typecheck, build, test green. Then a throwaway mock API OUTSIDE the repo (scratchpad, node http, obviously-mock data), run the app against it, and with Python Playwright + system Chrome (`chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])`) load every page, check console errors (OSM tile failures expected — ignore), exercise upload -> analyze -> save, screenshot ~1440px and ~390px, LOOK at them with Read, fix layout problems. Kill servers you start.
- Final message: concise report (implemented/verified/unverified, run commands, contract ambiguities; do not edit the contract).
