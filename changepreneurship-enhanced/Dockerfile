FROM alpine:3.24.4@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf AS frontend-toolchain

ARG TARGETARCH
RUN apk add --no-cache nodejs-current=26.13.1-r0 && \
    test "$(node --version)" = "v26.13.1"

# Use the same native pnpm package selected by the upstream npm installer.
RUN set -eu; \
    case "$TARGETARCH" in \
        amd64) platform=linux-x64-musl; integrity=03d274260d11771faa414e2a5edc32493e6db68f483aed738b87c3937e676dce8359a86081b70ab45bd93ca1702f6aa0517197397fff857bfacffb29e9e98ef0 ;; \
        arm64) platform=linux-arm64-musl; integrity=a4d0b7f24f8efbdd053a36cf3529f0d04edaa6ad4f2939b3ddf15ed5a9a7fa5cacfd4e642fefaece2afc6d18a1a3c38d73203777d114ef076a718d032a48fe24 ;; \
        *) echo "Unsupported pnpm platform: $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    archive=/tmp/pnpm.tgz; \
    wget -q -O "$archive" "https://registry.npmjs.org/@pnpm/exe.$platform/-/exe.$platform-12.15.0.tgz"; \
    printf '%s  %s\n' "$integrity" "$archive" | sha512sum -c -; \
    mkdir -p /usr/local/share/pnpm; \
    tar -xzf "$archive" -C /usr/local/share/pnpm --strip-components=1; \
    ln -s /usr/local/share/pnpm/pnpm /usr/local/bin/pnpm; \
    test "$(pnpm --version)" = "12.15.0"; \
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
FROM nginx:1.30.7-alpine3.24-slim@sha256:8c950211a641ec5b23f265450517001f6bcca533666120ebe36cb4cff3d00a55 AS runtime

RUN apk add --no-cache --upgrade \
        alpine-release=3.24.4-r0 \
        apk-tools=3.0.9-r0 \
        ca-certificates-bundle=20261020-r0 \
        libapk=3.0.9-r0 \
        libcrypto3=3.5.9-r0 \
        libssl3=3.5.9-r0 \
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
