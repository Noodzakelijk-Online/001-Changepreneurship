# syntax=docker/dockerfile:1
FROM alpine:3.24.4@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf AS python-inputs
ADD --checksum=sha256:8b5536d280142ecf6cdfe15d12a21ba1c65e300bbf7b28a8d0cdb849575797de https://www.python.org/ftp/python/3.15.2/Python-3.15.2.tar.xz /bootstrap/Python-3.15.2.tar.xz
ADD --checksum=sha256:d162669e3a7811c584b03690eaa11e796ad1d309aa8229d5dfe3cbcd68a90400 https://files.pythonhosted.org/packages/4f/b0/7dba2cb636d7f58e0d74e948ad1afc6b7923e84e82de025e9951a68055db/uv-0.13.5-py3-none-musllinux_1_1_x86_64.whl /bootstrap/wheels/uv-amd64.whl
ADD --checksum=sha256:2386c2dc9b59fc1d39b1c500e4319d71d3268232eb3b38e29cd6775d6269e8d4 https://files.pythonhosted.org/packages/e8/2e/5bf9acf9d11fb790420e258a875e13bba36bc890858350642aca185efe0e/uv-0.13.5-py3-none-manylinux_2_17_aarch64.manylinux2014_aarch64.musllinux_1_1_aarch64.whl /bootstrap/wheels/uv-arm64.whl
ADD --checksum=sha256:d7193f7c8e4e93f444fde0262bf90af30e16fa0ad0ad44cb553c87339b23cd1c https://files.pythonhosted.org/packages/63/34/ba1c580383c9eada3711951fef0795c80b829a078d72188184bcab9dd527/packaging-26.3-py3-none-any.whl /bootstrap/wheels/packaging.whl

FROM alpine:3.24.4@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf AS python-toolchain
ENV PYTHON_VERSION=3.15.2

ENV LANG=C.UTF-8
ENV PATH="/usr/local/bin:${PATH}"

# Install the application wheels offline without bundling a package installer.
RUN --mount=type=bind,from=python-inputs,source=/bootstrap/Python-3.15.2.tar.xz,target=/tmp/python.tar.xz \
    set -eu; \
    echo '8b5536d280142ecf6cdfe15d12a21ba1c65e300bbf7b28a8d0cdb849575797de  /tmp/python.tar.xz' | sha256sum -c -; \
    apk add --no-cache ca-certificates tzdata musl=1.2.6-r3 musl-utils=1.2.6-r3 zlib=1.4-r0; \
    apk add --no-cache --virtual .python-build \
        bluez-dev bzip2-dev dpkg dpkg-dev findutils g++ gcc gdbm-dev libc-dev libffi-dev \
        libnsl-dev libtirpc-dev linux-headers make mpdecimal-dev ncurses-dev openssl-dev \
        pax-utils readline-dev sqlite-dev tar tcl-dev tk-dev util-linux-dev xz xz-dev zlib-dev=1.4-r0 zstd-dev; \
    mkdir /tmp/cpython; \
    tar -xJf /tmp/python.tar.xz -C /tmp/cpython --strip-components=1; \
    cd /tmp/cpython; \
    arch="$(dpkg-architecture -q DEB_BUILD_GNU_TYPE)"; \
    stacks='-DTHREAD_STACK_SIZE=0x100000'; \
    case "$(apk --print-arch)" in \
      x86_64|aarch64) stacks="$stacks -fno-omit-frame-pointer -mno-omit-leaf-frame-pointer" ;; \
    esac; \
    LDFLAGS='-Wl,-rpath,/usr/local/lib -Wl,--strip-all' ./configure \
        --build="$arch" --enable-option-checking=fatal --enable-loadable-sqlite-extensions \
        --enable-shared --with-lto --with-ensurepip=no; \
    make -j4 "EXTRA_CFLAGS=$stacks"; \
    make install; \
    install -D -m 0644 LICENSE /usr/local/share/licenses/cpython/LICENSE; \
    cd /; rm -rf /tmp/cpython; \
    find /usr/local -type f \( -name '*.pyc' -o -name '*.pyo' -o -name '*.whl' -o -name 'libpython*.a' \) -delete; \
    find /usr/local -type d \( -name test -o -name tests -o -name idle_test \) -prune -exec rm -rf '{}' +; \
    find /usr/local -type f -executable -exec scanelf --needed --nobanner --format '%n#p' '{}' ';' \
        | tr ',' '\n' | sort -u | awk 'system("[ -e /usr/local/lib/" $1 " ]") != 0 { print "so:" $1 }' \
        | xargs -r apk add --no-network --virtual .python-runtime; \
    apk del --no-network .python-build; \
    for binary in python pydoc python-config; do \
        name="${binary%%-*}3${binary#${binary%%-*}}"; \
        ln -s "$name" "/usr/local/bin/$binary"; \
    done; \
    python -B -c 'import bz2, ctypes, curses, dbm.gnu, importlib.util, lzma, sqlite3, ssl, tkinter, venv, zlib; assert importlib.util.find_spec("pip") is None; assert not ssl.OPENSSL_VERSION.startswith("OpenSSL 1."); assert sqlite3.connect(":memory:").execute("SELECT 1").fetchone() == (1,)'; \
    python --version | grep -Fx "Python $PYTHON_VERSION"; \
    python -B -m venv --without-pip /tmp/ci-venv; \
    /tmp/ci-venv/bin/python -B -c 'import sys; assert sys.prefix != sys.base_prefix'; \
    rm -rf /tmp/ci-venv

CMD ["python3"]

# Resolve the locked runtime wheel set separately so build tooling and test
# dependencies cannot leak into the production image.
FROM python-toolchain AS uv-tool
ARG TARGETARCH
RUN --network=none --mount=type=bind,from=python-inputs,source=/bootstrap/wheels,target=/tmp/bootstrap \
    python -B -c 'from pathlib import Path; from zipfile import ZipFile; import sys; f = Path("/uv"); f.write_bytes(ZipFile(sys.argv[1]).read("uv-0.13.5.data/scripts/uv")); f.chmod(0o755)' \
        "/tmp/bootstrap/uv-${TARGETARCH}.whl"

FROM python-toolchain AS wheels
ENV UV_NO_CACHE=1 UV_NO_PROGRESS=1
WORKDIR /build
COPY requirements.txt constraints-py315.txt materialize_release_wheels.py ./
RUN --mount=type=bind,from=uv-tool,source=/uv,target=/uv \
    --mount=type=bind,from=python-inputs,source=/bootstrap/wheels/packaging.whl,target=/tmp/packaging.whl \
    /uv pip compile --python /usr/local/bin/python --format pylock.toml --no-build \
        --constraint constraints-py315.txt --index-url https://pypi.org/simple \
        --output-file pylock.release.toml requirements.txt >/dev/null && \
    PYTHONPATH=/tmp/packaging.whl python -B materialize_release_wheels.py \
        pylock.release.toml /wheels /requirements.release.txt

FROM python-toolchain AS app-runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# WeasyPrint renders the server-side phase PDF exports. Keep the native text
# shaping and font libraries in the runtime image, not the build-only wheel stage.
# Alpine 3.24 fixes CVE-2026-107891 in the matching musl and musl-utils packages.
RUN apk add --no-cache \
    font-dejavu \
    musl=1.2.6-r3 \
    musl-utils=1.2.6-r3 \
    zlib=1.4-r0 \
    so:libgobject-2.0.so.0 \
    so:libpango-1.0.so.0 \
    so:libharfbuzz.so.0 \
    so:libharfbuzz-subset.so.0 \
    so:libfontconfig.so.1 \
    so:libpangoft2-1.0.so.0

WORKDIR /app

COPY requirements.txt constraints-py315.txt ./
RUN --network=none --mount=type=bind,from=wheels,source=/wheels,target=/wheels \
    --mount=type=bind,from=wheels,source=/requirements.release.txt,target=/tmp/requirements.release.txt \
    --mount=type=bind,from=uv-tool,source=/uv,target=/uv \
    UV_NO_CACHE=1 /uv pip sync --system --offline --no-index --no-build \
        --find-links /wheels --require-hashes /tmp/requirements.release.txt && \
    /uv pip check --system

# Create non-root user for security
RUN adduser -D -u 1000 appuser

# Copy only production runtime inputs. Test suites, development launchers, and
# deterministic fixture seeders are intentionally absent.
COPY --chown=appuser:appuser migrations ./migrations
COPY --chown=appuser:appuser src ./src
COPY --chown=appuser:appuser gunicorn.conf.py migrate_upgrade.py wait_for_db.py wsgi.py ./

# Each worker healthcheck starts a fresh Python process under a small CPU quota.
RUN --network=none --mount=type=bind,source=precompile_worker_healthcheck.py,target=/app/precompile_worker_healthcheck.py \
    python -B precompile_worker_healthcheck.py

USER appuser

# Expose port
EXPOSE 5000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import requests; response = requests.get('http://localhost:5000/api/readiness', timeout=5); response.raise_for_status()" || exit 1

# Run migrations and start server
CMD ["sh", "-c", "python migrate_upgrade.py && python -m flask --app src.main backfill-stripe-purchase-identities && gunicorn -c gunicorn.conf.py wsgi:app"]

# The isolated fixture service opts into this target. Production builds use the
# final runtime target below and cannot invoke these destructive seeders.
FROM app-runtime AS e2e-fixtures
COPY --chown=appuser:appuser seed_demo_full.py seed_draft_phase3.py seed_action_lifecycle.py ./

FROM app-runtime AS runtime
