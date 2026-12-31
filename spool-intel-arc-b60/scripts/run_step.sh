#!/usr/bin/env bash
set -euo pipefail
base=$(cd -- "$(dirname -- "$0")" && pwd)
pidfile="$1"; slots="$2"; shift 2
unset OPENROUTER_API_KEY SPOOL_RENDER_MODEL VLLM_API_KEY HF_TOKEN HUGGING_FACE_HUB_TOKEN
unset SPOOL_PEER_URL SPOOL_PRO_URL SPOOL_CON_URL HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
for name in $(env | cut -d= -f1 | grep -E '^(LLAMA_ARG_|GGML_)' || true); do unset "$name"; done
export NO_PROXY='*' no_proxy='*'
export VLLM_BASE_URL=http://127.0.0.1:18410/v1
export SPOOL_MANAGER_URL=http://127.0.0.1:18410/v1
export SPOOL_ORCHESTRATOR_URL=http://127.0.0.1:18411/v1
export SPOOL_WORKER_URL=http://127.0.0.1:18412/v1
export SPOOL_BACKEND=llama
export SPOOL_IN_FLIGHT="$slots"
export SPOOL_ROOT="$base/spool"
export SPOOL_BIN="$base/spool/target/release/spool"
export SPOOL_RUNS="$base/runs"
export TMPDIR="$base/tmp"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
cd "$base/spool"
echo $$ > "$pidfile"
if [ "$1" = summary ]; then
 shift
 exec "$base/venv/bin/python" -u "$base/summarize.py" "$@"
fi
exec "$base/venv/bin/python" -u "$base/spool_runner.py" "$@"
