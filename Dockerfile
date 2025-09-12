# Stage 1: Build fpocket
FROM ubuntu:20.04 AS builder

ENV DEBIAN_FRONTEND=noninteractive

# RUN python -m venv dbt_venv && source dbt_venv/bin/activate && \
#     pip install --no-cache-dir dbt-postgres && deactivate

RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    python3-dev \
    git \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN ln -s /usr/bin/python3 /usr/bin/python

WORKDIR /usr/local/airflow
COPY dbt-requirements.txt ./
RUN python -m venv dbt_venv && . dbt_venv/bin/activate && \
    pip install --no-cache-dir -r dbt-requirements.txt && deactivate
# RUN apt-get update && apt-get install -y \
#     git \
#     build-essential \
#     && rm -rf /var/lib/apt/lists/*

RUN git clone https://github.com/Discngine/fpocket.git /opt/fpocket

WORKDIR /opt/fpocket

RUN make && make install

# Stage 2: Final image
FROM quay.io/astronomer/astro-runtime:12.7.1

COPY dbt-requirements.txt ./
RUN pip install --no-cache-dir -r dbt-requirements.txt

COPY --from=builder /usr/local/bin/fpocket /usr/local/bin/fpocket

# COPY .env /usr/local/airflow/.env

RUN airflow db init 