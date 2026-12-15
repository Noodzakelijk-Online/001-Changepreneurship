FROM alpine:3.25.0@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc

RUN apk add --no-cache \
        bash tzdata zstd icu-data-full nss_wrapper su-exec \
        libxml2=2.13.9-r5 postgresql18=18.7-r1 postgresql18-client=18.7-r1 \
        postgresql18-contrib=18.7-r1 postgresql18-jit=18.7-r1 postgresql18-contrib-jit=18.7-r1

ENV LANG=en_US.utf8
ENV PG_MAJOR=18
ENV PG_VERSION=18.7
ENV PGDATA=/var/lib/postgresql/18/docker
ENV PATH="/usr/libexec/postgresql18:${PATH}"

COPY --chmod=0755 docker-entrypoint.sh docker-ensure-initdb.sh /usr/local/bin/
COPY LICENSE.docker-library-postgres /usr/local/share/doc/docker-library-postgres/LICENSE

RUN set -eu; \
    printf '%s  %s\n' \
        48647812e68165e2943abe82a1a7cb8364d6e9f8b6b6aefc179868b66a327c46 /usr/local/bin/docker-entrypoint.sh \
        922ade6b23a312e65023349b36e873752b15ff38ae4c0ae461d74451e104f312 /usr/local/bin/docker-ensure-initdb.sh \
        | sha256sum -c -; \
    test "$(id -u postgres):$(id -g postgres)" = 70:70; \
    install -d -m 1777 -o postgres -g postgres /var/lib/postgresql; \
    ln -s "$(command -v su-exec)" /usr/local/bin/gosu; \
    ln -s docker-ensure-initdb.sh /usr/local/bin/docker-enforce-initdb.sh; \
    gosu postgres id -u | grep -Fx 70; \
    mkdir -p /docker-entrypoint-initdb.d; \
    sample="$(find /usr/share -type f -name postgresql.conf.sample)"; \
    test -f "$sample"; \
    sed -i -E "s!^#?(listen_addresses)[[:space:]]*=[[:space:]]*[^[:space:]]*.*!\1 = '*'!" "$sample"; \
    grep -Fx "listen_addresses = '*'" "$sample"; \
    postgres --version | grep -Fx 'postgres (PostgreSQL) 18.7'; \
    pg_restore --version | grep -Fx 'pg_restore (PostgreSQL) 18.7'

VOLUME /var/lib/postgresql
STOPSIGNAL SIGINT
EXPOSE 5432
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["postgres"]
