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

# Upgrading the image's torch can leave a stale, METADATA-less dist-info behind; then
# importlib.metadata.version("torch") is None and `import transformers` crashes. Move it aside.
STALE_DIR="$WORK_DIR/stale_dist_info"
STALE_DIR="$STALE_DIR" python - <<'EOF'
import collections, os, re, shutil, sysconfig
sp = sysconfig.get_paths()["purelib"]
stale = os.environ["STALE_DIR"]
groups = collections.defaultdict(list)
for n in os.listdir(sp):
    if n.endswith(".dist-info"):
        groups[re.split(r"-\d", n)[0].lower().replace("_", "-")].append(n)
for name, dirs in sorted(groups.items()):
    if len(dirs) < 2:
        continue
    for d in dirs:
        if not os.path.exists(os.path.join(sp, d, "METADATA")):
            os.makedirs(stale, exist_ok=True)
            shutil.move(os.path.join(sp, d), os.path.join(stale, d))
            print(f"moved stale dist-info {d} -> {stale}")
EOF

{
  echo "# LLaMA-Factory commit: $(git -C "$LF_DIR" rev-parse HEAD)"
  pip freeze
} > "$LOG_DIR/cloud_env_freeze.txt"

pip check
REQUIRE_CUDA="$REQUIRE_CUDA" python - <<'EOF'
import importlib.metadata as md
import os
import torch, transformers
from transformers import AutoConfig
print("torch", torch.__version__, "| transformers", transformers.__version__)
assert md.version("torch"), "torch metadata is broken (stale dist-info?)"
# jinja2 >= 3.1.6 is required to render chat templates.
import jinja2
assert tuple(int(x) for x in jinja2.__version__.split(".")[:3]) >= (3, 1, 6), f"jinja2 too old: {jinja2.__version__}"
# Qwen3.5 needs transformers >= 5; fails fast if the install drifted to 4.x.
from transformers.models.auto.configuration_auto import CONFIG_MAPPING
assert "qwen3_5" in CONFIG_MAPPING, "this transformers does not know qwen3_5"
if os.environ["REQUIRE_CUDA"] == "1":
    assert torch.cuda.is_available(), "CUDA is not available (set REQUIRE_CUDA=0 on a GPU-less instance)"
EOF
llamafactory-cli version
echo "Done. Env snapshot: $LOG_DIR/cloud_env_freeze.txt"
