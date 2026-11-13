# Resolve the locked runtime wheel set separately so build tooling and test
# dependencies cannot leak into the production image.
FROM python:3.15-alpine@sha256:2699b90f4d562a22e2dd076c82f964032f64814204bff36d271a54ba4cc2c7e2 AS wheels

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build
COPY requirements.txt constraints-py315.txt ./
RUN apk add --no-cache build-base python3-dev && \
    python -m pip install --upgrade pip==26.2.1 -c constraints-py315.txt && \
    python -m pip wheel \
        --no-deps \
        --wheel-dir /wheels \
        brotli==1.2.1 \
        -c constraints-py315.txt && \
    python -m pip wheel \
        --only-binary=:all: \
        --wheel-dir /wheels \
        --find-links=/wheels \
        pip==26.2.1 -r requirements.txt \
        -c constraints-py315.txt

FROM python:3.15-alpine@sha256:2699b90f4d562a22e2dd076c82f964032f64814204bff36d271a54ba4cc2c7e2 AS app-runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# WeasyPrint renders the server-side phase PDF exports. Keep the native text
# shaping and font libraries in the runtime image, not the build-only wheel stage.
RUN apk add --no-cache \
    font-dejavu \
    zlib=1.3.2-r1 \
    so:libgobject-2.0.so.0 \
    so:libpango-1.0.so.0 \
    so:libharfbuzz.so.0 \
    so:libharfbuzz-subset.so.0 \
    so:libfontconfig.so.1 \
    so:libpangoft2-1.0.so.0

WORKDIR /app

COPY requirements.txt constraints-py315.txt ./
COPY --from=wheels /wheels /wheels
RUN PIP_NO_INDEX=1 PIP_FIND_LINKS=/wheels \
    python -m pip install --upgrade pip==26.2.1 -c constraints-py315.txt && \
    PIP_NO_INDEX=1 PIP_FIND_LINKS=/wheels \
    python -m pip install -r requirements.txt -c constraints-py315.txt && \
    python -m pip uninstall -y pip && \
    rm -rf /wheels

# Create non-root user for security
RUN adduser -D -u 1000 appuser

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
