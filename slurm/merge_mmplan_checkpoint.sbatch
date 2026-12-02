#!/usr/bin/env bash
#SBATCH --job-name=mmplan-merge-4b
#SBATCH --partition=rtx6000
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=08:00:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
: "${MMPLAN_RUN_ID:?MMPLAN_RUN_ID is required}"
export PYTHONPATH="$PROJECT_ROOT/third_party/MM-Plan/verl:$PROJECT_ROOT${PYTHONPATH:+:$PYTHONPATH}"
RUN_DIR="$PROJECT_ROOT/runs/$MMPLAN_RUN_ID"
if [[ -n "${MMPLAN_CHECKPOINT_STEP:-}" ]]; then
  LATEST="global_step_${MMPLAN_CHECKPOINT_STEP}"
else
  LATEST=$(for CONFIG in "$RUN_DIR"/checkpoints/global_step_*/actor/huggingface/config.json; do
    [[ -f "$CONFIG" ]] && basename "$(dirname "$(dirname "$(dirname "$CONFIG")")")"
  done | sort -V | tail -1)
fi
[[ -n "$LATEST" ]] || exit 2
SOURCE="$RUN_DIR/checkpoints/$LATEST/actor"
TARGET=${MMPLAN_MERGED_TARGET:-$RUN_DIR/merged_hf_model}
[[ -d "$SOURCE" && ! -e "$TARGET" ]] || exit 2
cd "$PROJECT_ROOT/third_party/MM-Plan"
"$PROJECT_ROOT/.venvs/mmplan/bin/python" -m verl.model_merger merge \
  --backend fsdp --local_dir "$SOURCE" --target_dir "$TARGET"
