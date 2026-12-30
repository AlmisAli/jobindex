# Compile pinned frontend dependencies; Node is not part of the runtime image.
FROM node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e AS frontend
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY frontend ./frontend
COPY catalog ./catalog
COPY accounts ./accounts
COPY postings ./postings
RUN npm run build:frontend

# Official multi-platform image manifest, resolved from Docker Hub.
FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 AS dependencies
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
WORKDIR /build
COPY requirements.txt ./
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --require-hashes --only-binary=:all: -r requirements.txt

FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN groupadd --gid 10001 jobindex && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin jobindex
COPY --from=dependencies /opt/venv /opt/venv
COPY --chown=10001:10001 manage.py ./
COPY --chown=10001:10001 jobindex ./jobindex
COPY --chown=10001:10001 postings ./postings
COPY --chown=10001:10001 catalog ./catalog
COPY --chown=10001:10001 accounts ./accounts
COPY --chown=10001:10001 notifications ./notifications
COPY --chown=10001:10001 indexing ./indexing
COPY --from=frontend --chown=10001:10001 /build/catalog/static/catalog /app/catalog/static/catalog
RUN install -d -o 10001 -g 10001 /app/staticfiles
USER 10001:10001
RUN python manage.py collectstatic --noinput --settings=jobindex.settings_assets
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD ["python", "-c", "import os,urllib.request; r=urllib.request.Request('http://127.0.0.1:8000/health/ready/',headers={'Host':os.environ.get('JOBINDEX_HEALTH_HOST','localhost')}); urllib.request.urlopen(r,timeout=3).read()"]
CMD ["gunicorn", "jobindex.web_wsgi:application", "--bind=0.0.0.0:8000", "--workers=2", "--threads=2", "--timeout=30", "--graceful-timeout=30", "--worker-tmp-dir=/tmp", "--error-logfile=-", "--forwarded-allow-ips="]
