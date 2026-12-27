#!/usr/bin/env bash
# Makes this machine answer Lemon's calls. Run it again to update. It asks for sudo only for the service and the key file.
#   PROJECT=my-project DOMAIN=call.example.com SITE=https://example.com ./install.sh
set -euo pipefail
: "${PROJECT:?the Google Cloud project of the call server}" "${DOMAIN:?the address of the call server}"
cd "$(dirname "$0")/../.." && [[ $PWD == "$HOME/lemon" ]] || { echo "Clone the repo to ~/lemon first."; exit 1; }

# A cloned voice, if there is one. It is biometric data: it lives in a private bucket and on this machine, never in Git.
voice="$HOME/.config/lemon/voice.safetensors"
if gcloud --project "$PROJECT" storage objects describe "gs://$PROJECT-voice/voice.safetensors" >/dev/null 2>&1; then
  install -d -m 700 "$HOME/.config/lemon"
  gcloud --project "$PROJECT" storage cp --quiet "gs://$PROJECT-voice/voice.safetensors" "$voice"
  chmod 600 "$voice"
fi
[[ -f $voice ]] && export LEMON_VOICE="$voice"

# The brain needs an NVIDIA GPU and llama.cpp. Without them, Lemon still answers, with fixed sentences.
llama=""
for try in "$(command -v llama-server || true)" "$(command -v llama || echo "$HOME/.local/bin/llama") serve-child"; do
  [[ -x ${try%% *} ]] && { llama=$try; break; }
done
nvidia-smi >/dev/null 2>&1 || llama=""

uv sync --no-dev
uv run --no-dev lemon models ${llama:+--brain}

# The key comes from Secret Manager with your own Google sign-in. It is never shown, and only root can read the copy.
pair=$(gcloud --project "$PROJECT" secrets versions access latest --secret=livekit-keys)
[[ $pair == lemon*": "* ]] || { echo "The key has an unknown format."; exit 1; }
brain_key=$(openssl rand -hex 24)
sudo install -d -m 700 /etc/lemon
sudo install -m 600 /dev/stdin /etc/lemon/brain.env <<<"LEMON_BRAIN_KEY=$brain_key"
sudo install -m 600 /dev/stdin /etc/lemon/worker.env <<<"LIVEKIT_URL=wss://$DOMAIN
LIVEKIT_API_KEY=${pair%%: *}
LIVEKIT_API_SECRET=${pair#*: }
LEMON_VOICE=${LEMON_VOICE:-alba}
LEMON_BRAIN_URL=${llama:+http://127.0.0.1:8099/v1/}
LEMON_BRAIN_KEY=$brain_key
LEMON_SITE=${SITE:-}"

unit() {
  sed "s#@USER@#$USER#; s#@HOME@#$HOME#g; s#@LLAMA@#$llama#" "deploy/trinity/$1" | sudo install -m 644 /dev/stdin "/etc/systemd/system/$1"
}
unit lemon.service
if [[ -n $llama ]]; then
  unit lemon-brain.service
  sudo systemctl daemon-reload
  sudo systemctl enable lemon-brain
  sudo systemctl restart lemon-brain
  for _ in $(seq 45); do curl -sf http://127.0.0.1:8099/health >/dev/null && break; sleep 2; done
  if curl -sf http://127.0.0.1:8099/health >/dev/null; then
    echo "The brain is on."
  else
    echo "The brain did not start, so Lemon uses fixed sentences until it does. The last lines of its log:"
    sudo journalctl -u lemon-brain -n 15 --no-pager -o cat | cut -c1-300
  fi
else
  echo "No NVIDIA GPU or no llama.cpp here, so Lemon uses fixed sentences."
fi
sudo systemctl daemon-reload
sudo systemctl enable lemon
sudo systemctl restart lemon

for _ in $(seq 30); do
  if [[ $(sudo journalctl -u lemon --since -2min --no-pager) == *'registered worker'* ]]; then
    echo "Lemon waits for calls on this machine."
    exit 0
  fi
  sleep 2
done
echo "Lemon did not reach the call server. The last lines of its log:"
sudo journalctl -u lemon -n 15 --no-pager -o cat | cut -c1-300
exit 1
