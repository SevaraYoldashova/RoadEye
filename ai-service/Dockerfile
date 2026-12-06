FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    YOLO_OFFLINE=1 \
    YOLO_AUTOINSTALL=False \
    YOLO_CONFIG_DIR=/tmp/ultralytics \
    MODEL_PATH=/app/models/best.pt

RUN useradd --create-home --uid 10001 roadeye
WORKDIR /app

# CPU-only torch wheels first so ultralytics does not pull the multi-GB CUDA build.
RUN pip install torch torchvision --extra-index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install -r requirements.txt \
    # ultralytics depends on GUI opencv-python; keep only the headless build (no libGL in slim)
    && pip uninstall -y opencv-python \
    && pip install --force-reinstall --no-deps opencv-python-headless==5.1.0.95

COPY app ./app
COPY scripts ./scripts
# Weights are NOT baked in: mount them at /app/models (e.g. -v ./models:/app/models:ro).
RUN mkdir -p /app/models && chown -R roadeye:roadeye /app
VOLUME ["/app/models"]

USER roadeye
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
