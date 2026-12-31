FROM python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7
WORKDIR /workspace
COPY requirements.lock .
RUN python -V | grep '3.13.18' && pip --version | grep '26.2.2' && pip install --no-cache-dir --require-hashes -r requirements.lock
COPY . .
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001
