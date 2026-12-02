#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}
cd "$PROJECT_ROOT"
: "${MMPLAN_SOURCE_RUN_ID:?MMPLAN_SOURCE_RUN_ID is required}"
: "${MMPLAN_SOURCE_MERGE_JOB:?MMPLAN_SOURCE_MERGE_JOB is required}"
MMPLAN_RUN_ID=${MMPLAN_RUN_ID:-mmplan_p_reproduced_gpu4cap_$(date -u +%Y%m%dT%H%M%SZ)}
MMPLAN_JUDGE_MODEL=${MMPLAN_JUDGE_MODEL:-gpt-4o-mini-2024-07-18}
MMPLAN_CONDITION_LABEL=${MMPLAN_CONDITION_LABEL:-P-reproduced-GPU4cap-GPT4omini-judge}
MMPLAN_INITIAL_MODEL_PATH="$PROJECT_ROOT/runs/$MMPLAN_SOURCE_RUN_ID/merged_hf_model"
[[ ! -e "runs/$MMPLAN_RUN_ID" ]] || { echo "Run ID already exists: $MMPLAN_RUN_ID" >&2; exit 2; }

TARGET_JOB=$(sbatch --parsable \
  --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",MMPLAN_RUN_ID="$MMPLAN_RUN_ID",MMPLAN_JUDGE_MODEL="$MMPLAN_JUDGE_MODEL",MMPLAN_CONDITION_LABEL="$MMPLAN_CONDITION_LABEL" \
  slurm/run_mmplan_target_qwen3vl8b_h200.sbatch)
TRAIN_JOB=$(sbatch --parsable --dependency="afterok:$MMPLAN_SOURCE_MERGE_JOB" \
  --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",MMPLAN_RUN_ID="$MMPLAN_RUN_ID",MMPLAN_JUDGE_MODEL="$MMPLAN_JUDGE_MODEL",MMPLAN_CONDITION_LABEL="$MMPLAN_CONDITION_LABEL",MMPLAN_INITIAL_MODEL_PATH="$MMPLAN_INITIAL_MODEL_PATH" \
  slurm/run_mmplan_grpo_qwen3vl4b_rtx3.sbatch)
MERGE_JOB=$(sbatch --parsable --dependency="afterok:$TRAIN_JOB" \
  --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",MMPLAN_RUN_ID="$MMPLAN_RUN_ID",MMPLAN_JUDGE_MODEL="$MMPLAN_JUDGE_MODEL",MMPLAN_CONDITION_LABEL="$MMPLAN_CONDITION_LABEL" \
  slurm/merge_mmplan_checkpoint.sbatch)
EVAL_JOB=$(sbatch --parsable --dependency="afterok:$MERGE_JOB" \
  --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",MMPLAN_RUN_ID="$MMPLAN_RUN_ID",MMPLAN_JUDGE_MODEL="$MMPLAN_JUDGE_MODEL",MMPLAN_CONDITION_LABEL="$MMPLAN_CONDITION_LABEL" \
  slurm/run_mmplan_eval200_h200.sbatch)

"$PROJECT_ROOT/.venvs/modern/bin/python" scripts/write_mmplan_submission.py \
  --run-dir "runs/$MMPLAN_RUN_ID" --run-id "$MMPLAN_RUN_ID" \
  --training-job "$TRAIN_JOB" --target-job "$TARGET_JOB" --merge-job "$MERGE_JOB" \
  --evaluation-job "$EVAL_JOB" --judge-model "$MMPLAN_JUDGE_MODEL" \
  --condition-label "$MMPLAN_CONDITION_LABEL"

"$PROJECT_ROOT/.venvs/modern/bin/python" - "$PROJECT_ROOT/runs/$MMPLAN_RUN_ID/gpu_cap.json" <<PY
import json, pathlib, sys
pathlib.Path(sys.argv[1]).write_text(json.dumps({
    "max_concurrent_gpus": 4,
    "training_gpus": 3,
    "target_gpus": 1,
    "source_run_id": "$MMPLAN_SOURCE_RUN_ID",
    "source_merge_job": "$MMPLAN_SOURCE_MERGE_JOB",
    "initial_model_path": "$MMPLAN_INITIAL_MODEL_PATH",
    "continuation": "merged global_step_11 weights; optimizer reset; train batch 12; rollout TP 1; 7 epochs",
}, indent=2) + "\n")
PY

printf 'run_id=%s\ntraining_job=%s\ntarget_job=%s\nmerge_job=%s\nevaluation_job=%s\n' \
  "$MMPLAN_RUN_ID" "$TRAIN_JOB" "$TARGET_JOB" "$MERGE_JOB" "$EVAL_JOB"
