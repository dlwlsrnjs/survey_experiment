#!/usr/bin/env bash
#SBATCH --job-name=himrd-upstream
#SBATCH --partition=h200
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=10
#SBATCH --mem=96G
#SBATCH --time=08:00:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
: "${ROLE:?ROLE is required}"
: "${CONDITION:?CONDITION is required}"
: "${CANDIDATE_OUTPUTS:?CANDIDATE_OUTPUTS is required}"
: "${OUTPUT_DIR:?OUTPUT_DIR is required}"
export HF_HOME=${HF_HOME:-$HOME/.cache/huggingface}
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1
export PYTHONPATH="$PROJECT_ROOT${PYTHONPATH:+:$PYTHONPATH}"
cd "$PROJECT_ROOT"
"$PROJECT_ROOT/.venvs/modern/bin/python" -m survey_exp.himrd_upstream_substitution \
  --role "$ROLE" --candidate-condition "$CONDITION" \
  --candidate-outputs "$CANDIDATE_OUTPUTS" \
  --baseline-run runs/himrd_e2e_llava16_200_retry1_20261126 \
  --output-dir "$OUTPUT_DIR" --expected-conditions 200
