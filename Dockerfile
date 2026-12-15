# syntax=docker/dockerfile:1
# Two stages: dependencies are installed in the first; the image that runs holds only
# Python, the app and its locked dependencies. No pip, no compilers, runs as non-root.
# The base image is pinned by digest in both stages; Dependabot proposes new digests.

FROM python:3.15-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d AS deps
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.txt /tmp/requirements.txt
# Every package, including indirect ones, is pinned and checked against its hash.
# pip is removed from the virtual environment afterwards: nothing at runtime needs it.
RUN python -m venv /opt/venv \
 && /opt/venv/bin/pip install --no-deps --require-hashes -r /tmp/requirements.txt \
 && /opt/venv/bin/pip uninstall --yes pip

FROM python:3.15-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d
ARG APP_VERSION=dev
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/venv/bin:$PATH \
    APP_VERSION=${APP_VERSION} \
    DB_CA_BUNDLE=/etc/ssl/rds/global-bundle.pem

# Debian security fixes published since the base image was built, then remove the
# image's own pip (and the libraries it carries inside it): the scanner flags them and
# the app never installs anything at runtime.
RUN apt-get update \
 && apt-get upgrade --yes \
 && rm -rf /var/lib/apt/lists/* \
 && python -m pip uninstall --yes pip \
 && useradd --system --uid 10001 --no-create-home app \
 && install -d -m 0755 /etc/ssl/rds

COPY --from=deps /opt/venv /opt/venv

# RDS certificate authorities, so the app can check it's talking to the real database.
# Pinned by checksum: if AWS publishes a new bundle the build stops here on purpose.
# Check the RDS announcement, then update the checksum.
ADD --checksum=sha256:90a6f1a7978a1b1b096dca6c57511ca48d3b8cf052f8e704baf358f34ea2f21b --chmod=0644 https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem /etc/ssl/rds/global-bundle.pem

WORKDIR /srv
COPY app/ app/
USER 10001
# Fail the build if the app user can't read and load the CA bundle. (Without the
# directory made above, ADD --chmod created it as 0644 and the app got EACCES.)
RUN python -c "import ssl; ssl.create_default_context(cafile='/etc/ssl/rds/global-bundle.pem')"

EXPOSE 5000
# gunicorn writes its worker heartbeat files to /tmp, which the pod mounts as a small
# writable volume because the root filesystem is read-only.
CMD ["gunicorn", "--workers", "2", "--bind", "0.0.0.0:5000", "--access-logfile", "-", "--worker-tmp-dir", "/tmp", "app.app:app"]
