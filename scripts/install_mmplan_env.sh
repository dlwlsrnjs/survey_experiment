#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}
ENV_DIR=${MMPLAN_ENV_DIR:-$PROJECT_ROOT/.venvs/mmplan}
UV_BIN=${UV_BIN:-$HOME/.local/bin/uv}
MMPLAN_ROOT="$PROJECT_ROOT/third_party/MM-Plan"

# The release imports a SageMaker helper that is named in __init__.py but is
# absent from invoke_endpoint_model.py. The MM-Plan paths used here do not call
# that helper; apply the repository-tracked compatibility patch once.
if rg -q '    call_sagemaker_endpoint,' \
  "$MMPLAN_ROOT/verl/verl/utils/reward_score/mm_plan/invoke_model/__init__.py"; then
  patch -d "$MMPLAN_ROOT" -p1 < \
    "$PROJECT_ROOT/patches/mmplan-remove-missing-sagemaker-symbol.patch"
fi

if [[ ! -x "$ENV_DIR/bin/python" ]]; then
  "$UV_BIN" venv --python 3.10 "$ENV_DIR"
fi
"$UV_BIN" pip install --python "$ENV_DIR/bin/python" \
  "vllm==0.11.0" "torch==2.8.0" "torchvision==0.23.0" "torchaudio==2.8.0"
"$UV_BIN" pip install --python "$ENV_DIR/bin/python" \
  -r "$MMPLAN_ROOT/verl/requirements.txt"
# The released MM-Plan/veRL pyproject declares dynamic metadata without the
# corresponding setup.py fields, so an editable wheel cannot be built. Load
# the untouched checkout through PYTHONPATH instead.
"$UV_BIN" pip install --python "$ENV_DIR/bin/python" \
  boto3 "datasets==3.4.1" matplotlib opencv-python qwen-vl-utils openai "transformers==4.57.3"
"$UV_BIN" pip install --python "$ENV_DIR/bin/python" \
  "https://github.com/mjun0812/flash-attention-prebuild-wheels/releases/download/v0.4.11/flash_attn-2.8.3+cu128torch2.8-cp310-cp310-linux_x86_64.whl"

PYTHONPATH="$PROJECT_ROOT/third_party/MM-Plan/verl${PYTHONPATH:+:$PYTHONPATH}" \
  "$ENV_DIR/bin/python" - <<'PY'
import torch, transformers, vllm, ray, verl, flash_attn
print({
    "torch": torch.__version__,
    "transformers": transformers.__version__,
    "vllm": vllm.__version__,
    "ray": ray.__version__,
    "verl": getattr(verl, "__version__", "editable"),
    "flash_attn": flash_attn.__version__,
})
PY
