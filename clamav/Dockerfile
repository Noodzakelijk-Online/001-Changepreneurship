FROM alpine:3.25.0@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc

RUN apk add --no-cache \
    clamav-daemon=1.4.7-r0 \
    clamav-clamdscan=1.4.7-r0 \
    freshclam=1.4.7-r0 \
    libxml2=2.13.9-r5

# Retain ownership of the existing scanner database volume.
RUN addgroup -g 1000 scanner && \
    adduser -u 1000 -S -D -H -G scanner scanner && \
    install -d -m 0700 -o scanner -g scanner /var/lib/clamav && \
    test -s /etc/ssl/certs/ca-certificates.crt

COPY clamd.conf freshclam.conf /etc/clamav/
COPY --chmod=0755 run-clamav /usr/local/bin/run-clamav

USER 1000:1000
ENTRYPOINT ["/usr/local/bin/run-clamav"]
