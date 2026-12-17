#!/bin/bash
# Installs Docker Engine in a Debian WSL distro, from Docker's official repository.
# Usage (as root): bash docker-setup.sh <linux-username>
set -euo pipefail

user="${1:?Usage: docker-setup.sh <linux-username>}"
export DEBIAN_FRONTEND=noninteractive

# Retry downloads on a bad connection
echo 'Acquire::Retries "10";' > /etc/apt/apt.conf.d/80-retries

apt-get update -q
apt-get install -y -q ca-certificates curl
install -m 0755 -d /etc/apt/keyrings
curl -fsSL --retry 8 --retry-all-errors https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc

. /etc/os-release
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian $VERSION_CODENAME stable" \
  > /etc/apt/sources.list.d/docker.list

apt-get update -q
apt-get install -y -q docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

id "$user" >/dev/null 2>&1 || useradd -m -s /bin/bash "$user"
usermod -aG docker "$user"

# systemd starts Docker with the distro
printf '[boot]\nsystemd=true\n[user]\ndefault=%s\n' "$user" > /etc/wsl.conf
systemctl enable docker

echo "Done. Now run: wsl --terminate docker"
