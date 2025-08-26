# Stage 1: Build fpocket
FROM ubuntu:20.04 AS builder

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y \
    git \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN git clone https://github.com/Discngine/fpocket.git /opt/fpocket

WORKDIR /opt/fpocket

RUN make && make install

# Stage 2: Final image
FROM quay.io/astronomer/astro-runtime:12.7.1

COPY --from=builder /usr/local/bin/fpocket /usr/local/bin/fpocket

RUN airflow db init 