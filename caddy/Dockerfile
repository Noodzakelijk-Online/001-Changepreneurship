# syntax=docker/dockerfile:1
FROM alpine:3.25.0@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc AS toolchain-archives
ADD --checksum=sha256:174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91 https://dl.google.com/go/go1.27.5.linux-amd64.tar.gz /archives/go-amd64.tar.gz
ADD --checksum=sha256:6646f0fca41f88090aef3ebbfc2b93a80b33c329f16f8a140302809eea0ebbdb https://dl.google.com/go/go1.27.5.linux-arm64.tar.gz /archives/go-arm64.tar.gz

FROM alpine:3.25.0@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc AS build
ARG TARGETARCH
RUN --network=none --mount=type=bind,from=toolchain-archives,source=/archives,target=/tmp/archives \
    tar -C /usr/local -xf "/tmp/archives/go-${TARGETARCH}.tar.gz"
ENV PATH="/usr/local/go/bin:$PATH" GOTOOLCHAIN=local CGO_ENABLED=0
WORKDIR /src
COPY go.mod go.sum main.go ./
RUN go version && go mod download && go mod verify && \
    caddy_src="$(go list -m -f '{{.Dir}}' github.com/caddyserver/caddy/v2)" && \
    cp "$caddy_src/LICENSE" /LICENSE.caddy
RUN --network=none go build -p 4 -trimpath -buildvcs=false -mod=readonly -ldflags='-s -w' -o /caddy . && \
    go version -m /caddy >/modules.txt && \
    test "$(awk '$2=="github.com/caddyserver/caddy/v2" {print $3}' /modules.txt)" = v2.11.9 && \
    test "$(awk '$2=="golang.org/x/net" {print $3}' /modules.txt)" = v0.62.0 && \
    test "$(awk '$2=="github.com/go-jose/go-jose/v4" {print $3}' /modules.txt)" = v4.1.9 && \
    ! awk '$2=="github.com/go-jose/go-jose/v3" {found=1} END {exit !found}' /modules.txt && \
    awk '$1=="dep" {n++} END {print "CI_CADDY_LINKED_MODULES",n}' /modules.txt

FROM alpine:3.25.0@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc
RUN apk add --no-cache ca-certificates nss-tools tzdata
COPY --from=build /caddy /usr/bin/caddy
COPY --from=build /LICENSE.caddy /usr/share/licenses/caddy/LICENSE
ENV XDG_CONFIG_HOME=/config XDG_DATA_HOME=/data
WORKDIR /srv
EXPOSE 80 443 443/udp 2019
VOLUME /data /config
CMD ["caddy", "run", "--config", "/etc/caddy/Caddyfile", "--adapter", "caddyfile"]
