# syntax=docker/dockerfile:1
# Small, non-root, read-only-friendly image. Dependencies are pinned in requirements.txt.
FROM python:3.13-slim AS base

ARG APP_VERSION=dev
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_VERSION=${APP_VERSION} \
    DB_CA_BUNDLE=/etc/ssl/rds/global-bundle.pem

WORKDIR /srv
COPY requirements.txt .
# Every package, including indirect ones, is pinned and checked against its hash.
RUN pip install --no-deps --require-hashes -r requirements.txt

# RDS certificate authorities, so the app can check it's talking to the real database.
# Pinned by checksum: if AWS publishes a new bundle the build stops here on purpose.
# Check the RDS announcement, then update the checksum.
ADD --checksum=sha256:90a6f1a7978a1b1b096dca6c57511ca48d3b8cf052f8e704baf358f34ea2f21b --chmod=0644 https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem /etc/ssl/rds/global-bundle.pem

COPY app/ app/
RUN useradd --system --uid 10001 --no-create-home app
USER 10001

EXPOSE 5000
# gunicorn writes its worker heartbeat files to /tmp, which the pod mounts as a small
# writable volume because the root filesystem is read-only.
CMD ["gunicorn", "--workers", "2", "--bind", "0.0.0.0:5000", "--access-logfile", "-", "--worker-tmp-dir", "/tmp", "app.app:app"]
