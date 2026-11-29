#!/bin/bash
# Run as root on a throwaway test host. Creates the read-only account, then real faults.
#   setup_target.sh account "<public key>"
#   setup_target.sh faults
set -eu

account() {
  id sre-readonly > /dev/null 2>&1 || useradd --create-home --shell /bin/bash --groups systemd-journal sre-readonly
  install -d -m 700 -o sre-readonly -g sre-readonly /home/sre-readonly/.ssh
  echo "$1" > /home/sre-readonly/.ssh/authorized_keys
  chown sre-readonly: /home/sre-readonly/.ssh/authorized_keys
  chmod 600 /home/sre-readonly/.ssh/authorized_keys
}

unit() { # name, command, extra properties
  local name=$1 command=$2
  shift 2
  systemd-run --quiet --unit="$name" --property=Type=oneshot --no-block "$@" /bin/sh -c "$command"
}

faults() {
  systemctl reset-failed 'sre-*' 2> /dev/null || true
  systemctl stop 'sre-cpu-*' 2> /dev/null || true
  # A filesystem that is really full.
  truncate -s 64M /var/lib/full.img
  mkfs.ext4 -q -F /var/lib/full.img
  mkdir -p /full
  mountpoint -q /full || mount -o loop /var/lib/full.img /full
  dd if=/dev/zero of=/full/data bs=1M 2> /tmp/dd.log || true
  unit sre-enospc 'dd if=/dev/zero of=/full/more bs=1M count=20'
  unit sre-broken 'exit 3'
  unit sre-canary 'echo password=EXAMPLE-CANARY-VALUE-4'
  unit sre-oom 'exec python3 -c "x = bytearray(400 * 1024 * 1024)"' -p MemoryMax=60M -p MemorySwapMax=0
  unit sre-dns 'python3 -c "import socket; socket.getaddrinfo(\"db.example.com\", 5432)"; curl -sS -m 5 http://db.example.com' -p IPAddressDeny=any
  unit sre-network 'python3 -c "import socket; socket.create_connection((\"10.99.0.200\", 5432), 5)"; curl -sS --connect-timeout 5 http://192.0.2.10:5432'
  for n in $(seq "$(( $(nproc) * 3 ))"); do
    systemd-run --quiet --unit="sre-cpu-$n" --property=RuntimeMaxSec=1500 /bin/sh -c 'while :; do :; done'
  done
}

"$@"
