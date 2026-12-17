#!/usr/bin/env bash
# One-command environment rebuild on an AutoDL instance.
# Usage (on the cloud instance): bash scripts/cloud/setup_cloud.sh
set -euo pipefail

WORK_DIR=/root/autodl-tmp
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LF_DIR="$WORK_DIR/LLaMA-Factory"
LOG_DIR="$REPO_DIR/logs"

mkdir -p "$LOG_DIR"
cd "$WORK_DIR"

python - <<'EOF'
import sys
assert sys.version_info >= (3, 11), f"LLaMA-Factory needs Python >= 3.11, got {sys.version.split()[0]}"
print("python", sys.version.split()[0])
EOF

# The academic proxy is only needed for GitHub; it breaks pip mirrors, so turn it off afterwards.
if [ ! -d "$LF_DIR" ]; then
  [ -f /etc/network_turbo ] && source /etc/network_turbo
  git clone --depth 1 https://github.com/hiyouga/LLaMA-Factory.git "$LF_DIR"
  unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY
fi

cd "$LF_DIR"
pip install -e ".[metrics]"
pip install -U wandb huggingface_hub modelscope

pip freeze > "$LOG_DIR/cloud_env_freeze.txt"
llamafactory-cli version
echo "Done. Env snapshot: $LOG_DIR/cloud_env_freeze.txt"
