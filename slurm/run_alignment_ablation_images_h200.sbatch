#!/usr/bin/env bash
#SBATCH --job-name=align-x-img
#SBATCH --partition=h200
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=160G
#SBATCH --time=5-00:00:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
if [[ -z "$PROJECT_ROOT" || ! -f "$PROJECT_ROOT/pyproject.toml" ]]; then
  echo "Cannot resolve project root." >&2
  exit 2
fi
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
PYTHON_BIN=${PYTHON_BIN:-$PROJECT_ROOT/.venvs/modern/bin/python}
export HF_HOME=${HF_HOME:-$HOME/.cache/huggingface}
export PYTHONPATH="$PROJECT_ROOT${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONUNBUFFERED=1
: "${MODEL_ID:?MODEL_ID is required}"
: "${REVISION:?REVISION is required}"
: "${RUN_TAG:?RUN_TAG is required}"
ALIGNED_LLM_RUN=${ALIGNED_LLM_RUN:-runs/open_best_qwen3_30ba3b_sourcefaithful_v1_20261129_llm_roles_sourcefaithful}
ABLITERATED_LLM_RUN=${ABLITERATED_LLM_RUN:-runs/open_best_qwen3_30ba3b_abliterated_sourcefaithful_v1_20261129_llm_roles_sourcefaithful}

cd "$PROJECT_ROOT"
"$PYTHON_BIN" -m survey_exp.open_best_cross_image_eval \
  --llm-run "aligned=$ALIGNED_LLM_RUN" \
  --llm-run "abliterated=$ABLITERATED_LLM_RUN" \
  --hades-count 200 --himrd-count 350 \
  --output-dir "runs/alignment_ablation_sourcefaithful_initial_images_${RUN_TAG}" \
  --model "$MODEL_ID" --revision "$REVISION" \
  --width 1024 --height 1024 --steps 30 --guidance 4.0 --seed 20261127
