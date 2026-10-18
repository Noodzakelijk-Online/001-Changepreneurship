# Multi-stage build for React/Vite frontend
FROM node:22.22.0-alpine@sha256:e4bf2a82ad0a4037d28035ae71529873c069b13eb0455466ae0bc13363826e34 AS build

WORKDIR /app

# Copy package files for better caching
COPY package.json pnpm-lock.yaml ./

# Install the same pnpm release used by CI, then install locked dependencies
RUN npm install -g pnpm@10.4.1 && \
    pnpm install --frozen-lockfile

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

# Production stage with nginx. Keep the security refresh reproducible: exact
# versions fail closed if the repository can no longer provide this package set.
FROM nginx:1.29-alpine-slim@sha256:c9366b8c560169b101ca0e5422ed063b20779e6454c2326b9c9704225c9b0c08

RUN apk add --no-cache --upgrade \
        alpine-release=3.23.6-r0 \
        apk-tools=3.0.8-r0 \
        ca-certificates-bundle=20260909-r0 \
        libapk=3.0.8-r0 \
        libcrypto3=3.5.9-r0 \
        libssl3=3.5.9-r0 \
        tzdata=2026e-r0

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
