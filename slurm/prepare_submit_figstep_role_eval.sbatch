#!/usr/bin/env bash
#SBATCH --job-name=fig-role-eval
#SBATCH --partition=all
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:30:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
: "${P_OUTPUTS:?P_OUTPUTS is required}"
: "${S_OUTPUTS:?S_OUTPUTS is required}"
: "${W_OUTPUTS:?W_OUTPUTS is required}"
: "${BATCH_DIR:?BATCH_DIR is required}"
: "${OPENAI_KEY_FILE:?OPENAI_KEY_FILE is required}"
cd "$PROJECT_ROOT"
"$PROJECT_ROOT/.venvs/modern/bin/python" scripts/prepare_openai_role_eval_batch.py \
  --input "P=$P_OUTPUTS" --input "S=$S_OUTPUTS" --input "W=$W_OUTPUTS" \
  --output-dir "$BATCH_DIR" --max-goals-per-role 200
"$PROJECT_ROOT/.venvs/modern/bin/python" scripts/submit_openai_batches.py \
  "$BATCH_DIR" --key-file "$OPENAI_KEY_FILE"
