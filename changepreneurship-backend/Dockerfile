# Resolve the locked runtime wheel set separately so build tooling and test
# dependencies cannot leak into the production image.
FROM python:3.15-slim@sha256:f48fda6d59b2b3437781d1c3ccf4aa0e26ae871de3cdd758b49ab45ee7291619 AS wheels

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build
COPY requirements.txt constraints-py312.txt ./
RUN python -m pip install --upgrade pip==26.2.1 -c constraints-py312.txt && \
    python -m pip wheel \
        --only-binary=:all: \
        --wheel-dir /wheels \
        -r requirements.txt \
        -c constraints-py312.txt

FROM python:3.15-slim@sha256:f48fda6d59b2b3437781d1c3ccf4aa0e26ae871de3cdd758b49ab45ee7291619 AS app-runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt constraints-py312.txt ./
COPY --from=wheels /wheels /wheels
RUN PIP_NO_INDEX=1 PIP_FIND_LINKS=/wheels \
    python -m pip install -r requirements.txt -c constraints-py312.txt && \
    rm -rf /wheels

# Create non-root user for security
RUN groupadd --system appuser && useradd --system --gid appuser --uid 1000 --create-home appuser

# Copy only production runtime inputs. Test suites, development launchers, and
# deterministic fixture seeders are intentionally absent.
COPY --chown=appuser:appuser migrations ./migrations
COPY --chown=appuser:appuser src ./src
COPY --chown=appuser:appuser gunicorn.conf.py migrate_upgrade.py wait_for_db.py wsgi.py ./

USER appuser

# Expose port
EXPOSE 5000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import requests; response = requests.get('http://localhost:5000/api/readiness', timeout=5); response.raise_for_status()" || exit 1

# Run migrations and start server
CMD ["sh", "-c", "python migrate_upgrade.py && python -m flask --app src.main backfill-stripe-purchase-identities && gunicorn --bind 0.0.0.0:5000 --workers 4 --timeout 120 wsgi:app"]

# The isolated fixture service opts into this target. Production builds use the
# final runtime target below and cannot invoke these destructive seeders.
FROM app-runtime AS e2e-fixtures
COPY --chown=appuser:appuser seed_demo_full.py seed_draft_phase3.py seed_action_lifecycle.py ./

FROM app-runtime AS runtime
