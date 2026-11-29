#!/bin/bash
# Run as root on the throwaway control host.
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -yq --no-install-recommends docker.io docker-buildx git python3-pip python3-yaml nodejs npm jq > /dev/null
usermod -aG docker ubuntu
pip3 install -q --break-system-packages uv==0.11.26
cd /tmp
curl -fsSL -o kind https://github.com/kubernetes-sigs/kind/releases/download/v0.33.0/kind-linux-amd64
echo "aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d  kind" | sha256sum --check
install -m 755 kind /usr/local/bin/kind
K3S=$1 K3S_SHA256=$2
curl -fsSL -o k3s "https://github.com/k3s-io/k3s/releases/download/${K3S}/k3s"
echo "${K3S_SHA256}  k3s" | sha256sum --check
install -m 755 k3s /usr/local/bin/k3s
ln -sf k3s /usr/local/bin/kubectl
docker version --format '{{.Server.Version}}'
docker run --rm hello-world | head -2
