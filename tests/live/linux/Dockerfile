# A throwaway host for tests/live/run_linux.py. Not for any other use.
# debian:13-slim, pinned by digest
FROM debian@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0
RUN apt-get update \
    && apt-get install --yes --no-install-recommends systemd systemd-sysv dbus openssh-server iproute2 procps \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --shell /bin/bash --groups systemd-journal sre-readonly \
    && install -d -m 700 -o sre-readonly -g sre-readonly /home/sre-readonly/.ssh
COPY broken.service canary.service /etc/systemd/system/
RUN systemctl enable ssh broken canary
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
