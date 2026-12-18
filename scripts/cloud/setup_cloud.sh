#!/usr/bin/env bash
# One-command environment rebuild on an AutoDL instance.
# Usage (on the cloud instance): bash scripts/cloud/setup_cloud.sh
set -euo pipefail

WORK_DIR=/root/autodl-tmp
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
LF_DIR="$WORK_DIR/LLaMA-Factory"
LOG_DIR="$REPO_DIR/logs"

mkdir -p "$LOG_DIR"
cd "$WORK_DIR"

python - <<'EOF'
import sys
assert sys.version_info >= (3, 11), f"LLaMA-Factory needs Python >= 3.11, got {sys.version.split()[0]}"
print("python", sys.version.split()[0])
EOF

# AutoDL's academic proxy (/etc/network_turbo) is discontinued, so clone directly.
# If GitHub is unreachable, set GITHUB_MIRROR to a URL prefix, e.g. GITHUB_MIRROR=https://<mirror>/
# LF_COMMIT pins LLaMA-Factory to the commit this environment was verified with; set empty to use latest.
GITHUB_MIRROR="${GITHUB_MIRROR:-}"
LF_COMMIT="${LF_COMMIT-6f0ec85c4aca070985c00aaf9f4984f6d84bc759}"
REQUIRE_CUDA="${REQUIRE_CUDA:-1}"

if [ ! -d "$LF_DIR" ]; then
  git clone --depth 1 "${GITHUB_MIRROR}https://github.com/hiyouga/LLaMA-Factory.git" "$LF_DIR"
  if [ -n "$LF_COMMIT" ]; then
    git -C "$LF_DIR" fetch --depth 1 origin "$LF_COMMIT"
    git -C "$LF_DIR" checkout -q FETCH_HEAD
  fi
fi

cd "$LF_DIR"
# Constraints keep a rerun from drifting to newer, torch-incompatible versions.
pip install -c "$SCRIPT_DIR/constraints.txt" -e ".[metrics]"
pip install -c "$SCRIPT_DIR/constraints.txt" wandb huggingface_hub modelscope

{
  echo "# LLaMA-Factory commit: $(git -C "$LF_DIR" rev-parse HEAD)"
  pip freeze
} > "$LOG_DIR/cloud_env_freeze.txt"

pip check
REQUIRE_CUDA="$REQUIRE_CUDA" python - <<'EOF'
import os
import torch, transformers
print("torch", torch.__version__, "| transformers", transformers.__version__)
if os.environ["REQUIRE_CUDA"] == "1":
    assert torch.cuda.is_available(), "CUDA is not available (set REQUIRE_CUDA=0 on a GPU-less instance)"
EOF
llamafactory-cli version
echo "Done. Env snapshot: $LOG_DIR/cloud_env_freeze.txt"
