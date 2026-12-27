# KalKiHawa read-only API. Small image: only the API's packages, no model, no data folder, no secrets.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
WORKDIR /app

COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt

# Only what the API reads: its code, the city list, and the committed 2026 test files.
COPY src/kalkihawa/__init__.py src/kalkihawa/config.py src/kalkihawa/categories.py src/kalkihawa/monitoring.py src/kalkihawa/
COPY src/kalkihawa/api/ src/kalkihawa/api/
# the assistant (switched off unless ASSISTANT_ENABLED=true) and CPCB's health sentences it quotes
COPY src/kalkihawa/assistant/ src/kalkihawa/assistant/
COPY config/cities.json config/cpcb_health_statements.json config/
COPY reports/phase3b_test_predictions.csv reports/phase3b_test_summary.json reports/

# Run as a normal user, never root.
RUN useradd --create-home --uid 10001 kalkihawa
USER kalkihawa

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"
# --no-proxy-headers: uvicorn must not take the client address from headers itself (Render sets
# FORWARDED_ALLOW_IPS=* for Python services, which would trust a faked header); the API reads X-Forwarded-For
# itself, trusting only TRUSTED_PROXY_HOPS entries from the end (src/kalkihawa/api/app.py, visitor_address)
CMD ["uvicorn", "kalkihawa.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-proxy-headers"]
