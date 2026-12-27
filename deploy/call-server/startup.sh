#!/usr/bin/env bash
# Runs on the call server at every start, as root. It installs LiveKit behind Caddy, and changes nothing if all is in place.
set -euo pipefail
VERSION=1.14.1
meta() { curl -fsS -H 'Metadata-Flavor: Google' "http://metadata.google.internal/computeMetadata/v1/$1"; }
domain=$(meta instance/attributes/domain) project=$(meta project/project-id)

export DEBIAN_FRONTEND=noninteractive
if ! command -v caddy >/dev/null; then
  apt-get update -q && apt-get install -qy caddy unattended-upgrades
fi

if [[ "$(/usr/local/bin/livekit-server --version 2>/dev/null)" != *"$VERSION"* ]]; then
  work=$(mktemp -d) && cd "$work"
  base=https://github.com/livekit/livekit/releases/download/v$VERSION file=livekit_${VERSION}_linux_amd64.tar.gz
  curl -fsSLO "$base/$file" && curl -fsSLO "$base/checksums.txt"
  grep " $file\$" checksums.txt | sha256sum -c -
  tar xzf "$file" livekit-server && install -m 755 livekit-server /usr/local/bin/
fi

id livekit >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin livekit
install -d -m 750 -o root -g livekit /etc/livekit
# The key comes from Secret Manager at every start. It is never in the metadata, the disk image or this file.
token=$(meta instance/service-accounts/default/token | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
umask 077
curl -fsS -H @- "https://secretmanager.googleapis.com/v1/projects/$project/secrets/livekit-keys/versions/latest:access" \
  <<<"Authorization: Bearer $token" |
  python3 -c 'import base64,json,sys; sys.stdout.write(base64.b64decode(json.load(sys.stdin)["payload"]["data"]).decode())' >/etc/livekit/keys
chown livekit:livekit /etc/livekit/keys && chmod 600 /etc/livekit/keys # LiveKit refuses a key file that others can read
umask 022

cat >/etc/livekit/livekit.yaml <<'Y'
port: 7880
bind_addresses: [127.0.0.1] # only Caddy talks to it
key_file: /etc/livekit/keys
rtc:
  udp_port: 7882 # all sound uses one port
  tcp_port: 7881 # for networks that block UDP
  use_external_ip: true
room:
  max_participants: 3 # the caller, Lemon and Harshil
  empty_timeout: 20
  departure_timeout: 5
  enabled_codecs: [{ mime: audio/opus }] # sound only, no video
logging: { level: info, json: true }
Y

echo 'net.core.rmem_max=5000000' >/etc/sysctl.d/90-livekit.conf && sysctl -q --system

cat >/etc/systemd/system/livekit.service <<'U'
[Unit]
Description=LiveKit, Lemon's call server
After=network-online.target
Wants=network-online.target
[Service]
User=livekit
ExecStart=/usr/local/bin/livekit-server --config /etc/livekit/livekit.yaml
Restart=always
RestartSec=2
LimitNOFILE=65536
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
[Install]
WantedBy=multi-user.target
U

cat >/etc/caddy/Caddyfile <<C
$domain {
  reverse_proxy 127.0.0.1:7880
}
C

systemctl daemon-reload
systemctl enable -q livekit caddy
systemctl restart livekit
systemctl reload-or-restart caddy
echo "lemon: the call server is ready for $domain"
