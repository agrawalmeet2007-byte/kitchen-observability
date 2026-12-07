FROM python:3.12-slim
WORKDIR /app
RUN useradd --uid 10001 --create-home service && mkdir /data && chown service /data
COPY kitchen/ kitchen/
ENV PYTHONDONTWRITEBYTECODE=1 KITCHEN_HOST=0.0.0.0 KITCHEN_DB=/data/kitchen.sqlite3
USER service
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=4s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2)"
ENTRYPOINT ["python", "-m", "kitchen.server"]
