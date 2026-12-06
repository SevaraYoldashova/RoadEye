FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8080 \
    UPLOAD_DIR=/app/uploads

RUN useradd --create-home --uid 10001 roadeye
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
COPY migrations ./migrations
# Pre-create the upload dir so a fresh named volume inherits roadeye ownership.
RUN mkdir -p /app/uploads && chown -R roadeye:roadeye /app
VOLUME ["/app/uploads"]

USER roadeye
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,sys,urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/api/v1/health' % os.environ.get('PORT','8080'), timeout=4).status == 200 else 1)"

CMD ["python", "-m", "app"]
