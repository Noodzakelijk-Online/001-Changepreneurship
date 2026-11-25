FROM alpine:3.24.4@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf AS node-distribution

ARG TARGETARCH
RUN set -eu; \
    case "$TARGETARCH" in \
        amd64) platform=linux-x64; node_sha=518674de2b621728a5e4486f5fb3b7d2900bb3cc4aa97969edaa463db99f9778 ;; \
        arm64) platform=linux-arm64; node_sha=80a330b35415382878df18d41afbd106ea89bfb3be0087d6608e289a14c5cc7d ;; \
        *) echo "Unsupported Node.js platform: $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    archive="node-v26.13.1-$platform"; \
    wget -q -O /tmp/node.tgz "https://nodejs.org/dist/v26.13.1/$archive.tar.gz"; \
    printf '%s  %s\n' "$node_sha" /tmp/node.tgz | sha256sum -c -; \
    wget -q -O /tmp/npm.tgz https://registry.npmjs.org/npm/-/npm-12.2.3.tgz; \
    printf '%s  %s\n' a2f98d4517bbe89bdca7513a88e78f43a1fd66be1730eaea81f69e18d86d46f3f75d29762e8fdaf42d4de7f8d194b2ebb2a09e9bfa268067591e96796baca7d5 /tmp/npm.tgz | sha512sum -c -; \
    mkdir -p /node /npm; \
    tar -xzf /tmp/node.tgz -C /node --strip-components=1 "$archive/bin/node" "$archive/LICENSE"; \
    tar -xzf /tmp/npm.tgz -C /npm --strip-components=1; \
    rm /tmp/node.tgz /tmp/npm.tgz

FROM ubuntu:26.04@sha256:d66b366dac61b575bee2aef07e9c26e8070096fbe84a3d4d3eb0da069b5d76db AS node-toolchain

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get -o APT::Update::Error-Mode=any update && \
    apt-get install --yes --no-install-recommends ca-certificates && \
    sed -i 's|http://|https://|g' /etc/apt/sources.list.d/ubuntu.sources && \
    apt-get -o APT::Update::Error-Mode=any update && \
    apt-get install --yes --no-install-recommends libatomic1 && \
    rm -rf /var/lib/apt/lists/*

COPY --from=node-distribution /node/bin/node /usr/local/bin/node
COPY --from=node-distribution /node/LICENSE /usr/local/share/doc/node/LICENSE
COPY --from=node-distribution /npm /usr/local/lib/node_modules/npm

RUN ln -sf /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && \
    ln -sf /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx && \
    test "$(node --version)" = "v26.13.1" && \
    test "$(npm --version)" = "12.2.3" && \
    node -e "if (!process.report.getReport().header.glibcVersionRuntime) process.exit(1)"

FROM ubuntu:26.04@sha256:d66b366dac61b575bee2aef07e9c26e8070096fbe84a3d4d3eb0da069b5d76db

ARG DEBIAN_FRONTEND=noninteractive
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
WORKDIR /app

# Bootstrap the CA store using Ubuntu's signed indexes, then use HTTPS for
# subsequent downloads. The pinned Ubuntu base includes the APT security fix.
RUN apt-get -o APT::Update::Error-Mode=any update && \
    apt-get install --yes --no-install-recommends ca-certificates && \
    sed -i 's|http://|https://|g' /etc/apt/sources.list.d/ubuntu.sources && \
    apt-get -o APT::Update::Error-Mode=any update && \
    apt-get install --yes --no-install-recommends libatomic1 && \
    rm -rf /var/lib/apt/lists/*

COPY --from=node-toolchain /usr/local/bin/node /usr/local/bin/node
COPY --from=node-toolchain /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
COPY --from=node-toolchain /usr/local/share/doc/node/LICENSE /usr/local/share/doc/node/LICENSE

ENV PATH="/usr/local/bin:${PATH}"

RUN ln -sf /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && \
    ln -sf /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx && \
    test "$(node --version)" = "v26.13.1" && \
    test "$(npm --version)" = "12.2.3" && \
    node -e "if (!process.report.getReport().header.glibcVersionRuntime) process.exit(1)"

COPY package.json package-lock.json ./
RUN npm ci && \
    node node_modules/@playwright/test/cli.js --version && \
    node node_modules/@playwright/test/cli.js install --with-deps chromium firefox webkit && \
    apt-get purge --yes gstreamer1.0-plugins-bad && \
    test "$(dpkg-query -W -f='${Status}' libgstreamer-plugins-bad1.0-0)" = "install ok installed" && \
    rm -rf /var/lib/apt/lists/* && \
    chmod -R a+rX /ms-playwright && \
    rm -rf /usr/lib/node_modules/npm \
        /usr/local/lib/node_modules/npm \
        /usr/bin/npm \
        /usr/bin/npx \
        /usr/local/bin/npm \
        /usr/local/bin/npx

COPY . .

ENV CI=true

CMD ["node", "node_modules/@playwright/test/cli.js", "test"]
