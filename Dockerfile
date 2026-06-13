FROM python:3.13-slim

LABEL org.opencontainers.image.title="shiftbox" \
      org.opencontainers.image.description="Shared single directory with upload, download, and text file editing." \
      org.opencontainers.image.source="https://github.com/KeeperOfStack/shiftbox" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SHIFTBOX_HOST=0.0.0.0 \
    SHIFTBOX_PORT=8099 \
    SHIFTBOX_DATA=/data

WORKDIR /app
COPY app.py /app/app.py
RUN useradd --create-home --uid 10001 shiftbox && mkdir -p /data && chown -R shiftbox:shiftbox /data /app
USER shiftbox
VOLUME ["/data"]
EXPOSE 8099
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8099/healthz', timeout=3).read()"

CMD ["python", "/app/app.py"]
