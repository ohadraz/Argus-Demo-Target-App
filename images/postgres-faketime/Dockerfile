# Postgres on the stack's clock. The official image plus libfaketime, which a
# service turns on with `LD_PRELOAD` and points at the clock writer's spec file -
# see `sim-clock` in docker-compose.yml. Nothing is faked until a service asks.
#
# libfaketime is built here rather than installed, to leave out its faked waits
# (`FAKE_SLEEP`). Those wrap every blocking call - `epoll_wait` among them, where
# a backend waiting on a lock sits - and hand anything reading the clock inside
# one the wall's time. Postgres's alarm for `deadlock_timeout`, `lock_timeout`
# and `statement_timeout` reads it there, so a deadlock went unnoticed for as
# long as the simulated clock was ahead. The faked waits matter only with a
# speed factor, which this stack never gives libfaketime.
FROM postgres:16 AS libfaketime

ARG LIBFAKETIME_RELEASE=0.9.14

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential ca-certificates curl \
    && curl -fsSL "https://github.com/wolfcw/libfaketime/archive/refs/tags/v${LIBFAKETIME_RELEASE}.tar.gz" \
       | tar -xz -C /tmp \
    && sed -i 's/ -DFAKE_SLEEP//' "/tmp/libfaketime-${LIBFAKETIME_RELEASE}/src/Makefile" \
    && make -C "/tmp/libfaketime-${LIBFAKETIME_RELEASE}/src" libfaketime.so.1 \
    && cp "/tmp/libfaketime-${LIBFAKETIME_RELEASE}/src/libfaketime.so.1" /libfaketime.so.1

FROM postgres:16

# At one path whatever the architecture, which the compose file's preload names:
# a preload of a path that is not there is ignored.
COPY --from=libfaketime /libfaketime.so.1 /usr/local/lib/libfaketime.so.1
