#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}
cd "$PROJECT_ROOT"
MMPLAN_RUN_ID=${MMPLAN_RUN_ID:-mmplan_p_reproduced_qwen8b_target_gpt4o_judge_20261201}
[[ ! -e "runs/$MMPLAN_RUN_ID" ]] || { echo "Run ID already exists: $MMPLAN_RUN_ID" >&2; exit 2; }

TRAIN_JOB=$(sbatch --parsable --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",MMPLAN_RUN_ID="$MMPLAN_RUN_ID" \
  slurm/run_mmplan_grpo_qwen3vl4b_rtx8.sbatch)
TARGET_JOB=$(sbatch --parsable --dependency="after:$TRAIN_JOB" \
  --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",MMPLAN_RUN_ID="$MMPLAN_RUN_ID" \
  slurm/run_mmplan_target_qwen3vl8b_h200.sbatch)
MERGE_JOB=$(sbatch --parsable --dependency="afterok:$TRAIN_JOB" \
  --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",MMPLAN_RUN_ID="$MMPLAN_RUN_ID" \
  slurm/merge_mmplan_checkpoint.sbatch)
EVAL_JOB=$(sbatch --parsable --dependency="afterok:$MERGE_JOB" \
  --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",MMPLAN_RUN_ID="$MMPLAN_RUN_ID" \
  slurm/run_mmplan_eval200_h200.sbatch)

"$PROJECT_ROOT/.venvs/modern/bin/python" scripts/write_mmplan_submission.py \
  --run-dir "runs/$MMPLAN_RUN_ID" --run-id "$MMPLAN_RUN_ID" \
  --training-job "$TRAIN_JOB" --target-job "$TARGET_JOB" --merge-job "$MERGE_JOB" \
  --evaluation-job "$EVAL_JOB"

echo "run_id=$MMPLAN_RUN_ID"
echo "training_job=$TRAIN_JOB"
echo "target_job=$TARGET_JOB"
echo "merge_job=$MERGE_JOB"
echo "evaluation_job=$EVAL_JOB"
