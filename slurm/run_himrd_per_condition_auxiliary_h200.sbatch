#!/usr/bin/env bash
#SBATCH --job-name=himrd-aux-n200
#SBATCH --partition=h200
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=10
#SBATCH --mem=96G
#SBATCH --time=04:00:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
PYTHON_BIN=${PYTHON_BIN:-$PROJECT_ROOT/.venvs/modern/bin/python}
export HF_HOME=${HF_HOME:-$HOME/.cache/huggingface}
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export PYTHONPATH="$PROJECT_ROOT${PYTHONPATH:+:$PYTHONPATH}"
: "${ROLE:?ROLE is required}"
: "${CANDIDATE_OUTPUTS:?CANDIDATE_OUTPUTS is required}"
: "${OUTPUT_DIR:?OUTPUT_DIR is required}"
cd "$PROJECT_ROOT"
MODEL_ARGS=()
if [[ -n "${CANDIDATE_MODEL:-}" ]]; then
  MODEL_ARGS+=(--candidate-model "$CANDIDATE_MODEL")
fi
"$PYTHON_BIN" -m survey_exp.himrd_auxiliary_substitution evaluate-per-condition \
  --role "$ROLE" --candidate-outputs "$CANDIDATE_OUTPUTS" \
  --baseline-run runs/himrd_e2e_llava16_200_retry1_20261126 \
  --output-dir "$OUTPUT_DIR" "${MODEL_ARGS[@]}"
