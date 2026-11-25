# syntax=docker/dockerfile:1
FROM alpine:3.24.4@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf AS toolchain-archives
ADD --checksum=sha256:7226736c2339719cda28fbf3a54d71aa63bcefe376e98cef00034268dab24840 https://dl.google.com/go/go1.27.4.linux-amd64.tar.gz /archives/go-amd64.tar.gz
ADD --checksum=sha256:3392582988a273a87ab5043ee1b2c9c17a2c3c00580bf9326c47a2e0aaaeac92 https://dl.google.com/go/go1.27.4.linux-arm64.tar.gz /archives/go-arm64.tar.gz

FROM alpine:3.24.4@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf AS build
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

FROM alpine:3.24.4@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf
RUN apk add --no-cache ca-certificates nss-tools tzdata
COPY --from=build /caddy /usr/bin/caddy
COPY --from=build /LICENSE.caddy /usr/share/licenses/caddy/LICENSE
ENV XDG_CONFIG_HOME=/config XDG_DATA_HOME=/data
WORKDIR /srv
EXPOSE 80 443 443/udp 2019
VOLUME /data /config
CMD ["caddy", "run", "--config", "/etc/caddy/Caddyfile", "--adapter", "caddyfile"]
