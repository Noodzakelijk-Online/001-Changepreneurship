# syntax=docker/dockerfile:1
FROM alpine:3.25.0@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc AS build
RUN apk add --no-cache python3 py3-setuptools make git g++ gcompat nodejs=26.15.0-r1 nodejs-dev=26.15.0-r1
ENV npm_config_nodedir=/usr
WORKDIR /usr/src/app
ADD --checksum=sha256:98271f2bbd75d65fe7ff20b1bd4b150ef6aa35f08cbbb72da79fcf878742e168 https://codeload.github.com/redis/RedisInsight/tar.gz/b78f60417892e0d4b723cb4b50ffea12a123b562 /tmp/source.tar.gz
ADD --checksum=sha256:fa0711dd513fa1386bbad3962a292cb813461cb57dedf07d6eb7efe76dffe897 https://registry.npmjs.org/npm/-/npm-12.2.3.tgz /tmp/npm.tgz
RUN tar -xzf /tmp/source.tar.gz --strip-components=1 \
    && mkdir -p /opt/npm \
    && tar -xzf /tmp/npm.tgz -C /opt/npm --strip-components=1 \
    && ln -s /opt/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s /opt/npm/bin/npx-cli.js /usr/local/bin/npx \
    && test "$(npm --version)" = 12.2.3
RUN --mount=type=cache,id=redisinsight-npm,target=/root/.npm,sharing=locked \
    npm ci --ignore-scripts --no-fund --no-audit && npx --no-install patch-package
RUN --mount=type=cache,id=redisinsight-npm,target=/root/.npm,sharing=locked \
    npm ci --prefix redisinsight/api --no-fund --no-audit
RUN npm run build:ui && npm run build:statics && npm run build:api
# npm 12 requires an explicit approval for the locked native runtime module.
RUN node -e 'const fs=require("node:fs"); const path="redisinsight/api/package.json"; const pkg=JSON.parse(fs.readFileSync(path)); pkg.allowScripts={...pkg.allowScripts,"better-sqlite3@13.0.3":true}; fs.writeFileSync(path,JSON.stringify(pkg,null,2)+"\n");'
RUN --mount=type=cache,id=redisinsight-npm,target=/root/.npm,sharing=locked \
    npm ci --prefix redisinsight/api --omit=dev --no-fund --no-audit

FROM alpine:3.25.0@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc
RUN apk add --no-cache nodejs=26.15.0-r1 ca-certificates libcrypto3 libssl3 \
    && addgroup -g 1000 node && adduser -D -u 1000 -G node node \
    && mkdir -p /data && chown node:node /data
ENV NODE_ENV=production RI_SERVE_STATICS=true RI_BUILD_TYPE=DOCKER_ON_PREMISE RI_APP_FOLDER_ABSOLUTE_PATH=/data
WORKDIR /usr/src/app
COPY --from=build --chown=node:node /usr/src/app/redisinsight/api/dist ./redisinsight/api/dist
COPY --from=build --chown=node:node /usr/src/app/redisinsight/api/node_modules ./redisinsight/api/node_modules
COPY --from=build --chown=node:node /usr/src/app/redisinsight/ui/dist ./redisinsight/ui/dist
COPY --from=build --chown=node:node --chmod=755 /usr/src/app/docker-entry.sh ./
EXPOSE 5540
USER node
RUN node -e 'const assert=require("node:assert/strict"); const DB=require("./redisinsight/api/node_modules/better-sqlite3"); const db=new DB(":memory:"); assert.equal(db.prepare("SELECT 1 AS ready").get().ready,1); db.close();'
ENTRYPOINT ["./docker-entry.sh", "node", "redisinsight/api/dist/src/main"]
