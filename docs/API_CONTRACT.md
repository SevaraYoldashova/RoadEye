# RoadEye API Contract (v1)

Single source of truth shared by the **frontend**, **Go backend** and **Python AI service**.
If an implementation needs to deviate, change this file first.

> **Implementation note (2026-11-29):** the original brief called for a Go backend. Go modules could not be downloaded in the
> build sandbox (egress policy), so the backend is implemented in **Python (FastAPI + psycopg 3)** and serves exactly the same
> REST contract. The contract is language-agnostic, so a Go port can replace it later without touching the frontend or AI service.

Ports (local dev): frontend `5173` (Docker: `3000`), backend `8080`, AI service `8000`, PostgreSQL `5432`.
The frontend only ever talks to the backend, using **relative** URLs (`/api/v1/...`, `/uploads/...`).
Vite dev server and the production nginx both proxy `/api` and `/uploads` to the backend.

---

## 0. Conventions

- JSON, UTF-8, `snake_case` keys. Timestamps are RFC 3339 UTC strings.
- Auth: `Authorization: Bearer <jwt>`. **Read endpoints are public. Write endpoints need a token.**
- Error envelope (all non-2xx JSON responses, both services):

```json
{ "error": { "code": "validation_error", "message": "Human readable summary", "details": { "field": "reason" } } }
```

`details` is optional. Codes: `validation_error` (400/422), `invalid_image` (400), `unauthorized` (401),
`forbidden` (403), `not_found` (404), `conflict` (409), `payload_too_large` (413),
`unsupported_media_type` (415), `ai_unavailable` (503), `ai_error` (502), `internal_error` (500).

### Enumerations

| `damage_category` | label |
|---|---|
| `pothole` | Pothole |
| `longitudinal_crack` | Longitudinal Crack |
| `transverse_crack` | Transverse Crack |
| `alligator_crack` | Alligator Crack |
| `other_damage` | Other Road Damage |

"Cracks" in dashboard totals = `longitudinal_crack + transverse_crack + alligator_crack`.

`verification_status`: `unverified` | `verified` | `rejected`.
`source`: `ai_model` (real model inference) | `ai_demo` (demo-mode sample detections) | `manual` | `seed_demo` (seeded demonstration data).
`is_demo` is `true` iff `source` is `ai_demo` or `seed_demo`. Demo records must always be visibly labelled in the UI.
`user.role`: `user` | `reviewer` | `admin`.

### Shared shapes

```jsonc
// Bbox: normalised 0..1, origin top-left
{ "x": 0.31, "y": 0.52, "width": 0.18, "height": 0.12 }

// Detection
{
  "id": 12,                       // only present when persisted (report detail)
  "category": "pothole",
  "category_label": "Pothole",
  "raw_label": "D40 Pothole",     // label exactly as emitted by the model
  "confidence": 0.8731,           // 0..1
  "bbox": { "x":0.31, "y":0.52, "width":0.18, "height":0.12 },
  "is_demo": false
}

// User (public subset)
{ "id": 1, "display_name": "Demo Admin" }

// Report (list item)
{
  "id": 12,
  "code": "RE-000012",
  "damage_category": "pothole",
  "category_label": "Pothole",
  "confidence": 0.8731,           // null for manual reports
  "latitude": 37.9601,
  "longitude": 58.3261,
  "location_description": "Demo Site 03 - Central Ave",
  "description": "free text or empty string",
  "verification_status": "unverified",
  "source": "ai_model",
  "is_demo": false,
  "image_url": "/uploads/abc.jpg",                // null if none
  "annotated_image_url": "/uploads/abc_annotated.jpg", // null if none
  "detection_count": 2,
  "created_by": { "id": 1, "display_name": "Demo Admin" },   // null for seeded demo data
  "created_at": "2026-11-27T10:00:00Z",
  "updated_at": "2026-11-27T10:00:00Z"
}

// Report detail = Report +
{ "detections": [Detection], "notes": [ { "id":1, "body":"...", "author": {User}|null, "created_at":"..." } ] }
```

---

## 1. Backend public API (`/api/v1`)

### GET `/health`  (public)
```json
{
  "status": "ok",                       // "ok" | "degraded"
  "version": "0.1.0",
  "time": "2026-11-27T10:00:00Z",
  "services": {
    "database": { "status": "ok" },
    "ai": { "status": "ok", "mode": "demo", "model_name": null, "model_version": null, "message": "..." }
  }
}
```
`services.ai.status`: `ok` | `unavailable`. `mode`: `model` | `demo` | `unavailable`.

### GET `/meta`  (public)
```json
{
  "version": "0.1.0",
  "limits": {
    "max_upload_bytes": 10485760,
    "accepted_mime_types": ["image/jpeg", "image/png", "image/webp"],
    "default_confidence": 0.25, "min_confidence": 0.05, "max_confidence": 0.95
  },
  "map": { "default_center": { "lat": 37.95, "lng": 58.38 }, "default_zoom": 12 },
  "categories": [ { "key": "pothole", "label": "Pothole" } ],
  "statuses": [ { "key": "unverified", "label": "Unverified" } ],
  "demo": { "seed_data_enabled": true, "demo_credentials": { "email": "demo@roadeye.local", "password": "roadeye-demo" } }
}
```
`demo_credentials` is only non-null when `SEED_DEMO_DATA=true` (hackathon convenience; the login page may prefill it).

### POST `/auth/login`  (public)
Request `{ "email": "...", "password": "..." }` ->
`200 { "token": "<jwt>", "expires_at": "...", "user": { "id":1, "email":"...", "display_name":"...", "role":"admin" } }`; `401` on bad credentials.

### GET `/auth/me`  (auth) -> `200 { "id", "email", "display_name", "role" }`

### POST `/detections/analyze`  (auth)
`multipart/form-data`: `image` (file, required), `confidence` (float, optional, 0.05-0.95).

`200`:
```json
{
  "analysis_id": "8f14e45f-ceea-467f-a0e6-0a0b1b4c4c11",
  "mode": "model",                     // "model" | "demo"
  "is_demo": false,
  "notice": null,                      // string when demo: "DEMO MODE: sample detections, not real AI output."
  "disclaimer": "Preliminary AI observation. Requires human verification.",
  "model": { "name": "YOLO26n_RDD_Base", "version": null, "labels": ["D00 Longitudinal","D10 Transverse","D20 Alligator","D40 Pothole"] },
  "confidence_threshold": 0.25,
  "processing_ms": 143,                // AI service inference + drawing time
  "image": { "url": "/uploads/x.jpg", "width": 1920, "height": 1080, "size_bytes": 482113, "format": "jpeg" },
  "annotated_image_url": "/uploads/x_annotated.jpg",
  "detections": [ Detection ],         // may be empty: "no damage detected" is a valid, honest result
  "created_at": "2026-11-27T10:00:00Z"
}
```
Errors: `400 invalid_image`, `413 payload_too_large`, `415 unsupported_media_type`, `503 ai_unavailable`, `502 ai_error`.
The backend persists the analysis server-side (table `analyses`); saving a report references `analysis_id`
and the server copies detections from the stored analysis. The client never re-submits detections.

### GET `/reports`  (public)
Query: `search` (matches code like `RE-12`/`12`, location_description, description, category label),
`category`, `status`, `include_demo` (default `true`), `page` (default 1), `page_size` (default 20, max 500),
`sort` (`created_at` | `confidence`, default `created_at`), `order` (`asc`|`desc`, default `desc`).
`200 { "items": [Report], "page": 1, "page_size": 20, "total": 57, "total_pages": 3 }`
(The map page uses `page_size=500`.)

### POST `/reports`  (auth)
```json
{
  "analysis_id": "uuid | omit",
  "damage_category": "pothole | omit",
  "latitude": 37.96, "longitude": 58.32,
  "location_description": "optional, <= 300 chars",
  "description": "optional, <= 2000 chars"
}
```
Rules: lat in [-90,90], lon in [-180,180]. With `analysis_id` (must belong to the caller and be unused): image, annotated image and
detections are copied from the analysis; `source` = `ai_model` or `ai_demo` per analysis mode; `damage_category` defaults to the
highest-confidence detection's category and `confidence` is that detection's confidence. If the analysis has no detections,
`damage_category` is required (human override) and `confidence` is null. Without `analysis_id`: `damage_category` required,
`source` = `manual`, `confidence` null. `201 Report` (detail shape). `400/422` validation, `404` unknown analysis, `409` analysis already used.

### GET `/reports/{id}`  (public) -> `200 Report detail`, `404`.

### PATCH `/reports/{id}/status`  (auth, role `reviewer` or `admin`)
`{ "status": "verified", "note": "optional" }` -> `200 Report detail`. A non-empty `note` is also stored as a report note.

### POST `/reports/{id}/notes`  (auth)  `{ "body": "1..2000 chars" }` -> `201 note`.

### DELETE `/reports/{id}`  (auth; report owner or `admin`) -> `204`. `403` otherwise.

### GET `/dashboard/stats`  (public)  query `include_demo` (default true)
```json
{
  "includes_demo": true,
  "totals": { "total_reports": 57, "potholes": 21, "cracks": 30, "verified": 14, "demo_reports": 52 },
  "over_time": [ { "date": "2026-11-01", "count": 3 } ],            // last 30 days, zero-filled
  "categories": [ { "category": "pothole", "label": "Pothole", "count": 21 } ],
  "locations": [ { "label": "Demo Site 03 - Central Ave", "count": 4 } ]   // top 8 by location_description
}
```

### GET `/analytics`  (public)  query `include_demo` (default true), `days` (7-365, default 30), `granularity` (`day`|`week`, default `day`)
```json
{
  "includes_demo": true,
  "generated_at": "...",
  "categories": [ { "category": "pothole", "label": "Pothole", "count": 21 } ],
  "timeline": [ { "date": "2026-11-01", "count": 3 } ],              // date = day, or Monday of the week
  "verification": [ { "status": "verified", "label": "Verified", "count": 14 } ],
  "geographic": [ { "latitude": 37.95, "longitude": 58.38, "count": 6, "label": "Demo Site 03 - Central Ave" } ],  // ~0.01 deg grid cells
  "confidence_distribution": [ { "from": 0.5, "to": 0.6, "count": 7 } ]  // ten 0.1-wide buckets 0.0-1.0; only reports with a confidence
}
```

### Static: GET `/uploads/{file}` serves stored images (original and `_annotated`).

---

## 2. AI service internal API (Python / FastAPI, not exposed to browsers)

### GET `/health`
```json
{
  "status": "ok",
  "mode": "model",                     // "model" | "demo" | "unavailable"
  "model_loaded": true,
  "demo_reason": null,                 // string when mode == demo or unavailable
  "model": {
    "name": "YOLO26n_RDD_Base",
    "version": null,
    "labels": ["D00 Longitudinal", "D10 Transverse", "D20 Alligator", "D40 Pothole"],   // read from the loaded weights (model.names)
    "label_mapping": { "D00 Longitudinal": "longitudinal_crack", "D40 Pothole": "pothole" },
    "unmapped_labels": []              // labels that fell back to other_damage
  },
  "uptime_s": 12.3
}
```
In demo mode `model` is `null`.

### POST `/v1/detect`
`multipart/form-data`: `image` (file), `confidence` (float, optional; default env `CONFIDENCE_THRESHOLD`, 0.25).
`200`:
```json
{
  "mode": "demo",
  "is_demo": true,
  "notice": "DEMO MODE: sample detections, not real AI output.",
  "model": { "name": "demo-sample-detections", "version": null, "labels": [] },
  "confidence_threshold": 0.25,
  "processing_ms": 21,
  "image": { "width": 1920, "height": 1080, "format": "jpeg" },
  "detections": [ { "category":"pothole", "category_label":"Pothole", "raw_label":"demo:pothole", "confidence":0.91, "bbox":{...}, "is_demo":true } ],
  "annotated_image_base64": "<base64 JPEG, long side <= 1600px>"
}
```
Errors use the standard envelope: `400 invalid_image`, `413 payload_too_large`, `415 unsupported_media_type`,
`503 ai_unavailable` (mode `unavailable`), `500 internal_error`.
Demo-mode annotated images must have a visible "DEMO - sample detections, not real AI output" banner drawn into the pixels.

### Environment (AI service)
`PORT=8000`, `MODEL_PATH=models/best.pt`, `MODEL_NAME` (optional display name), `DEMO_MODE=auto|true|false`
(`auto`: demo only when weights are missing/unloadable; `false`: never demo -> mode `unavailable`; `true`: force demo),
`CONFIDENCE_THRESHOLD=0.25`, `IOU_THRESHOLD=0.45`, `IMAGE_SIZE=640`, `MAX_IMAGE_BYTES=10485760`,
`MAX_IMAGE_PIXELS=50000000`, `LABEL_MAP_PATH` (optional JSON `{raw_label: category}` overriding built-in mapping).

---

## 3. Design tokens (frontend + map)

Light, calm "smart-city infrastructure" look. Navy text `#0B1F3A`, muted `#5B6B7F`, page bg `#F5F7FA`, surface white,
border `#E3E8EF`, accent teal `#0F766E` (hover `#115E59`, tint `#E6F4F1`).
Category colours: pothole `#DC2626`, longitudinal_crack `#D97706`, transverse_crack `#2563EB`,
alligator_crack `#7C3AED`, other_damage `#475569`.
Status colours: unverified amber, verified green, rejected slate/red.
Font: Inter (system fallback).
