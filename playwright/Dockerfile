FROM mcr.microsoft.com/playwright:v1.64.1-noble@sha256:47b510dd9230bf0b9bfc9b20102241e577ea7a99334ab4c3ca19f19770e9b8ea

WORKDIR /app

# The official image contains the matching browsers and their system libraries.
# Keep WebKit's shared library and remove only the optional plugin bundle.
RUN apt-get purge --yes gstreamer1.0-plugins-bad && \
    test "$(dpkg-query -W -f='${Status}' libgstreamer-plugins-bad1.0-0)" = "install ok installed" && \
    rm -rf /var/lib/apt/lists/*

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
