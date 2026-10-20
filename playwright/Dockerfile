# Use the official glibc distribution, not Alpine's musl binary, in Noble.
# Verified against Docker Hub and upstream Node/Playwright sources 2026-10-20.
FROM node:26.12.0-bookworm-slim@sha256:298992629d69bbd5b2b03ad57094d8e4fcb3a8eeb7c4e25d29de656519568913 AS node-toolchain

RUN npm install -g npm@12.2.0 && \
    test "$(node --version)" = "v26.12.0" && \
    test "$(npm --version)" = "12.2.0"

FROM mcr.microsoft.com/playwright:v1.64.1-noble@sha256:7852dc5a7d72f5fe458a597d690f6c42fbc8e9e26ddfa95f8e6ef552558d9bbf

WORKDIR /app

# The official image contains the matching browsers and their system libraries.
# Keep WebKit's shared library while removing the optional plugin bundle.
# Remove the inherited Node 24 package so no stale second runtime remains.
# WebKit already supplies libatomic1, also required by official Node >=25.
RUN apt-get purge --yes nodejs gstreamer1.0-plugins-bad && \
    test "$(dpkg-query -W -f='${Status}' libgstreamer-plugins-bad1.0-0)" = "install ok installed" && \
    test "$(dpkg-query -W -f='${Status}' libatomic1)" = "install ok installed" && \
    rm -rf /var/lib/apt/lists/*

COPY --from=node-toolchain /usr/local/bin/node /usr/local/bin/node
COPY --from=node-toolchain /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
COPY --from=node-toolchain /usr/local/LICENSE /usr/local/share/doc/node/LICENSE

ENV PATH="/usr/local/bin:${PATH}"

RUN ln -sf /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && \
    ln -sf /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx && \
    test "$(node --version)" = "v26.12.0" && \
    test "$(npm --version)" = "12.2.0" && \
    node -e "if (!process.report.getReport().header.glibcVersionRuntime) process.exit(1)"

COPY package.json package-lock.json ./
RUN npm ci && \
    node node_modules/@playwright/test/cli.js --version && \
    rm -rf /usr/lib/node_modules/npm \
        /usr/local/lib/node_modules/npm \
        /usr/bin/npm \
        /usr/bin/npx \
        /usr/local/bin/npm \
        /usr/local/bin/npx

COPY . .

ENV CI=true
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

CMD ["node", "node_modules/@playwright/test/cli.js", "test"]
