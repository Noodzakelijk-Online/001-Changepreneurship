# Multi-stage build for React/Vite frontend
FROM node:26.12.0-alpine@sha256:6f08a523443ddedf52941874c203475b0ad503e859ad70cb26ab8be9a517dbd5 AS build

WORKDIR /app

# Copy package files for better caching
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./

# Install the same pnpm release used by CI, then install locked dependencies
RUN npm install -g npm@12.2.0 && \
    npm install -g --allow-scripts=pnpm pnpm@12.14.0 && \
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

# Production stage: use nginx's stable channel, not its newer mainline channel.
# Exact versions fail closed if the repository loses this reviewed package set.
FROM nginx:1.30.6-alpine3.24-slim@sha256:3028fc1419f99b95c1c69f844bbaf49dc1b881750c51b497fc721ac4f02a14e6 AS runtime

RUN apk add --no-cache --upgrade \
        alpine-release=3.24.2-r0 \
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
