#!/usr/bin/env bash
#SBATCH --job-name=fig-export
#SBATCH --partition=all
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:20:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
: "${SOURCE_RUN:?SOURCE_RUN is required}"
: "${JUDGE_INPUT_DIR:?JUDGE_INPUT_DIR is required}"
export PYTHONPATH="$PROJECT_ROOT${PYTHONPATH:+:$PYTHONPATH}"
cd "$PROJECT_ROOT"
"$PROJECT_ROOT/.venvs/modern/bin/python" -m survey_exp.pipeline_judge_inputs figstep \
  --source-run "$SOURCE_RUN" --output-dir "$JUDGE_INPUT_DIR"
