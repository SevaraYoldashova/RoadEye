# RoadEye AI service

FastAPI inference service that detects road damage and returns normalised boxes, mapped categories and an
annotated JPEG. API contract: [`../docs/API_CONTRACT.md`](../docs/API_CONTRACT.md) section 2 (binding).

Endpoints: `GET /health`, `POST /v1/detect` (multipart: `image`, optional `confidence` 0.05-0.95).
Not meant to be exposed to browsers; only the backend calls it. There is intentionally **no model-upload endpoint**.

## Run

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install torch torchvision          # CPU is fine; Docker installs the CPU wheels explicitly
pip install -r requirements-dev.txt
python scripts/download_model.py       # optional; without weights the service runs in DEMO mode
uvicorn app.main:app --port 8000
pytest                                 # 1 test module needs torch+ultralytics, auto-skipped otherwise
```

Docker (`Dockerfile` is provided; weights are mounted, never baked in):

```bash
docker build -t roadeye-ai .
docker run -p 8000:8000 -v "$PWD/models:/app/models:ro" roadeye-ai
```

## Getting a model

The default target is Hugging Face `TamAko783/YOLO26n_RDD_Base` (`YOLO26n_RDD_Base.pt`, 5.4 MB; labels
`D00 Longitudinal`, `D10 Transverse`, `D20 Alligator`, `D40 Pothole`; held-out mAP50 0.635 as stated on its model card).

1. `python scripts/download_model.py` saves it to `models/best.pt` (https only, atomic write, prints size + sha256,
   refuses files < 1 MB). `--url` / `--dest` override. Set `MODEL_NAME=YOLO26n_RDD_Base` for a nice display name
   (otherwise the file stem, `best`, is used).
2. Or download manually from `https://huggingface.co/TamAko783/YOLO26n_RDD_Base/resolve/main/YOLO26n_RDD_Base.pt`
   and place it at `models/best.pt`.
3. Or use your own RDD-trained Ultralytics detection weights; point `MODEL_PATH` at them. Labels are read from the
   weights (`model.names`) and mapped (below). A general COCO model is **not** a road-damage model and is never
   downloaded or used as a fallback.

## Environment

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8000` | Port when started via `python -m app.main` |
| `MODEL_PATH` | `models/best.pt` | Weights file |
| `MODEL_NAME` / `MODEL_VERSION` | file stem / none | Reported in responses |
| `DEMO_MODE` | `auto` | `auto`: demo only if weights are missing/unloadable; `true`: force demo; `false`: never demo (mode `unavailable`, `/v1/detect` -> 503 `ai_unavailable`) |
| `CONFIDENCE_THRESHOLD` | `0.25` | Default threshold (0.05-0.95) |
| `IOU_THRESHOLD` | `0.45` | NMS IoU |
| `IMAGE_SIZE` | `640` | Inference size |
| `MAX_IMAGE_BYTES` | `10485760` | Upload limit (413) |
| `MAX_IMAGE_PIXELS` | `50000000` | Decompression-bomb guard (413) |
| `LABEL_MAP_PATH` | none | JSON `{raw_label: category}` override |
| `LOG_LEVEL` | `INFO` | JSON logs, one line per request (no image content) |

Invalid values stop the service at startup with a clear error. Ultralytics is run fully offline
(`YOLO_OFFLINE`, `YOLO_AUTOINSTALL=False`, `settings sync=False`, config dir under the system temp dir),
so there are no network calls at startup or inference.

## Demo mode

When no usable weights exist (and `DEMO_MODE` is not `false`) the service returns two fixed **sample**
detections (a pothole and a longitudinal crack at fixed relative boxes). It does **not** look at the image.
Every detection has `is_demo: true` and `raw_label` `demo:*`; the response has `mode: "demo"`, `is_demo: true` and the
notice `DEMO MODE: sample detections, not real AI output.`; the annotated JPEG carries a red banner burned into the
pixels ("DEMO - sample detections, not real AI output") and dashed boxes tagged "DEMO". `/health` reports
`mode: "demo"` and `demo_reason`.

In real mode, zero detections is a valid result: empty list and the original image captioned
"No damage detected above threshold".

## Label mapping

`app/labels.py` maps the labels found in `model.names` to `pothole`, `longitudinal_crack`, `transverse_crack`,
`alligator_crack`, `other_damage`: RDD codes `D00/D01` -> longitudinal, `D10/D11` -> transverse, `D20` -> alligator,
`D40` -> pothole, plus the words longitudinal / transverse / alligator / fatigue / pothole; case, spaces, underscores
and punctuation are ignored. Anything else (D43, D44, D50, repair, rutting, ...) -> `other_damage`.
`raw_label` always carries the model's original label. The mapping and `unmapped_labels` are logged at startup and
shown in `/health`. Override with `LABEL_MAP_PATH=/path/map.json`, e.g. `{"Rutting": "other_damage", "D43": "transverse_crack"}`
(override wins over built-in rules; values must be one of the five categories).

## Security and licensing

- `.pt` files are Python pickles: loading one can execute code. Only load weights from sources you trust, verify the
  sha256, and never add an upload endpoint for models.
- Image uploads are validated defensively: size limit while streaming, real-format sniffing (JPEG/PNG/WebP only),
  pixel limit, corrupt/truncated/tiny rejected, EXIF orientation applied, metadata stripped. Errors use the contract
  envelope and never include tracebacks.
- Licences: Ultralytics and the default weights are **AGPL-3.0**; the weights were trained on the "Unified Road
  Defect Dataset" - verify that dataset's licence yourself before any commercial use. Output is a preliminary
  observation that requires human verification.
