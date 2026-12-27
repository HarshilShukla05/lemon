#!/bin/bash
# Test one local model on this computer's GPU: evals/local.sh <model.gguf> [command that starts llama.cpp's server, such as "llama serve-child"]
# It starts its own server on port 8099, runs the written calls, prints speed and memory, and stops the server again.
set -euo pipefail
model=$1; read -ra server <<<"${2:-llama-server}"
cd "$(dirname "$0")/.."
log=$(mktemp)
"${server[@]}" -m "$model" -ngl 99 -c 4096 -np 1 --host 127.0.0.1 --port 8099 --jinja >"$log" 2>&1 &
trap 'kill %1 2>/dev/null; wait 2>/dev/null; rm -f "$log"' EXIT
for _ in $(seq 60); do curl -sf http://127.0.0.1:8099/health >/dev/null && break; sleep 1; done
curl -sf http://127.0.0.1:8099/health >/dev/null || { tail -5 "$log"; exit 1; }
uv run --no-sync python evals/calls.py http://127.0.0.1:8099/v1/ "$(basename "$model")" \
  '{"temperature": 0.6, "chat_template_kwargs": {"enable_thinking": false}}'
nvidia-smi --query-gpu=memory.used,memory.free --format=csv,noheader || true
grep -oE '[^t] eval time.*|prompt eval time.*' "$log" | awk '/prompt/ {p += $5; pn += $8} !/prompt/ {e += $4; en += $7}
  END {if (p && e) printf "reads %.0f tokens a second, writes %.0f\n", pn / p * 1000, en / e * 1000}'
