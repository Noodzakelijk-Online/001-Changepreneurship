FROM alpine:3.25.0@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc AS frontend-toolchain

ARG TARGETARCH
RUN apk add --no-cache nodejs-current=26.15.0-r0 && \
    test "$(node --version)" = "v26.15.0"

# Use the same native pnpm package selected by the upstream npm installer.
RUN set -eu; \
    case "$TARGETARCH" in \
        amd64) platform=linux-x64-musl; integrity=cd4040c7d408b60957b91d5db3a05808d8bf2be8d8cc8b217ce51971af30adb6ab56ff65e9db1c93b6034d5e4bbbf239b251b9f8df37c28eedc628fd6b3cdd9d ;; \
        arm64) platform=linux-arm64-musl; integrity=40bc5341d22fe3c621103569aa38d63ced431ce6a5a3498729feb8cb1c05a48b5fd0cd68252f7e0dd1a3d8e281ea0eb964807d440b08995e2b3a5eba666fd5a9 ;; \
        *) echo "Unsupported pnpm platform: $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    archive=/tmp/pnpm.tgz; \
    wget -q -O "$archive" "https://registry.npmjs.org/@pnpm/exe.$platform/-/exe.$platform-12.29.0.tgz"; \
    printf '%s  %s\n' "$integrity" "$archive" | sha512sum -c -; \
    mkdir -p /usr/local/share/pnpm; \
    tar -xzf "$archive" -C /usr/local/share/pnpm --strip-components=1; \
    ln -s /usr/local/share/pnpm/pnpm /usr/local/bin/pnpm; \
    test "$(pnpm --version)" = "12.29.0"; \
    rm "$archive"

# Multi-stage build for React/Vite frontend
FROM frontend-toolchain AS build

WORKDIR /app

# Copy package files for better caching
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./

# Install the same pnpm release used by CI, then install locked dependencies
RUN pnpm install --frozen-lockfile

# Copy application code
COPY . .

# Vite exposes only VITE_-prefixed build-time values. Production builds leave
# this unset; isolated demo/E2E images may inject an allowlisted label.
ARG VITE_APP_MODE
ENV VITE_APP_MODE=${VITE_APP_MODE}

# Public notice contact details only: these values are included in browser JS.
# Missing values stay visibly unconfirmed; never put secrets in VITE_ values.
ARG VITE_PRIVACY_OPERATOR
ARG VITE_PRIVACY_EMAIL
ENV VITE_PRIVACY_OPERATOR=${VITE_PRIVACY_OPERATOR}
ENV VITE_PRIVACY_EMAIL=${VITE_PRIVACY_EMAIL}

# Build the application
RUN pnpm build

# Production stage: use nginx's stable channel, not its newer mainline channel.
# Exact versions fail closed if the repository loses this reviewed package set.
FROM nginx:1.30.9-alpine3.24-slim@sha256:2192246648c6f5e77d39051cc572201eca0eb006a4bad0347eeab4768415b682 AS runtime

RUN apk add --no-cache --upgrade \
        alpine-release=3.24.4-r0 \
        apk-tools=3.0.12-r0 \
        ca-certificates-bundle=20261020-r0 \
        libapk=3.0.12-r0 \
        libcrypto3=3.5.10-r0 \
        libssl3=3.5.10-r0 \
        tzdata=2026f-r0

# Copy custom nginx config
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy built files from build stage
COPY --from=build /app/dist /usr/share/nginx/html

# Create non-root user
RUN addgroup -g 1000 appuser && \
    adduser -D -u 1000 -G appuser appuser && \
    chown -R appuser:appuser /usr/share/nginx/html && \
    chown -R appuser:appuser /var/cache/nginx && \
    chown -R appuser:appuser /var/log/nginx && \
    touch /var/run/nginx.pid && \
    chown -R appuser:appuser /var/run/nginx.pid

USER appuser

# Expose port
EXPOSE 80

# Health check - check if nginx is serving content
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD wget --quiet --tries=1 --spider http://localhost/index.html || exit 1

# Start nginx
CMD ["nginx", "-g", "daemon off;"]
