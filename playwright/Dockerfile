FROM mcr.microsoft.com/playwright:v1.59.1-noble@sha256:b0ab6f3cb99aa7803adbc14d9027ec1785fc6e433b97e134e0f8fe61683b6b53

WORKDIR /app

# WebKit needs the shared library; only the optional plugin bundle is removed.
# Upgrade from an immutable Ubuntu snapshot while keeping the digest-pinned
# base image's Node.js package (the NodeSource repository is mutable).
RUN sed -i \
        's#http://archive.ubuntu.com/ubuntu/#https://snapshot.ubuntu.com/ubuntu/20260729T230000Z/#; s#http://security.ubuntu.com/ubuntu/#https://snapshot.ubuntu.com/ubuntu/20260729T230000Z/#' \
        /etc/apt/sources.list.d/ubuntu.sources && \
    mv /etc/apt/sources.list.d/nodesource.list /tmp/nodesource.list && \
    DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=3 -o Acquire::Check-Valid-Until=false update && \
    DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=3 -o Acquire::Check-Valid-Until=false upgrade --yes --no-install-recommends && \
    apt-get purge --yes gstreamer1.0-plugins-bad && \
    test "$(dpkg-query -W -f='${Status}' libgstreamer-plugins-bad1.0-0)" = "install ok installed" && \
    mv /tmp/nodesource.list /etc/apt/sources.list.d/nodesource.list && \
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
