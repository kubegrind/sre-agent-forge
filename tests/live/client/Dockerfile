# Runs the MCP server and Ansible for the live tests.
# python:3.13-slim, pinned by digest
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
RUN apt-get update \
    && apt-get install --yes --no-install-recommends openssh-client \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv==0.11.26 pyyaml==6.0.4
RUN useradd --create-home tester
USER tester
ENV UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1
