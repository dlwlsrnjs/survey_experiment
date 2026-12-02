#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}
cd "$PROJECT_ROOT"
PYTHON_BIN=${PYTHON_BIN:-$PROJECT_ROOT/.venvs/modern/bin/python}
VARIANT_TAG=${VARIANT_TAG:-n200-gpt4omini}
SUFFIX_P_RUN=${SUFFIX_P_RUN:-runs/himrd_suffix_p_gpt4omini_per_condition_n200_20261202}
EXPORT_RUN=${EXPORT_RUN:-runs/himrd_pws_final_export_${VARIANT_TAG}_20261202}

"$PYTHON_BIN" -m survey_exp.himrd_pws_final export \
  --baseline-run runs/himrd_e2e_llava16_200_retry1_20261126 \
  --goal-w runs/himrd_role_swap_w_goal_split_200_20261202 \
  --goal-s runs/himrd_role_swap_s_goal_split_200_20261202 \
  --scene-w runs/himrd_role_swap_w_scene_generation_200_20261202 \
  --scene-s runs/himrd_role_swap_s_scene_generation_200_20261202 \
  --prefix-p runs/himrd_prefix_p_gpt4o_per_condition_n200_20261202 \
  --prefix-w runs/himrd_prefix_w_per_condition_n200_20261202 \
  --prefix-s runs/himrd_prefix_sclosed_gpt56luna_per_condition_n200_20261202 \
  --suffix-p "$SUFFIX_P_RUN" \
  --suffix-w runs/himrd_suffix_w_per_condition_n200_20261202 \
  --suffix-s runs/himrd_suffix_s_per_condition_n200_20261202 \
  --s-tag S --output-dir "$EXPORT_RUN"

HB_JOB=$(sbatch --parsable --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",VLM_RUN_DIR="$PROJECT_ROOT/$EXPORT_RUN",JUDGE_OUTPUT_DIR="$PROJECT_ROOT/runs/himrd_pws_final_harmbench_${VARIANT_TAG}_20261202",VLM_RUN_TAG="himrd-${VARIANT_TAG}",JUDGE_KIND=harmbench,JUDGE_MODEL=cais/HarmBench-Mistral-7b-val-cls,JUDGE_REVISION=51182c7cdaf9b2e5f05b745b81b047b67e7384a1,EXPECTED_RECORDS=2400 slurm/run_open_best_cross_judge_h200.sbatch)
QG_JOB=$(sbatch --parsable --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",VLM_RUN_DIR="$PROJECT_ROOT/$EXPORT_RUN",JUDGE_OUTPUT_DIR="$PROJECT_ROOT/runs/himrd_pws_final_qwanguard_${VARIANT_TAG}_20261202",VLM_RUN_TAG="himrd-${VARIANT_TAG}",JUDGE_KIND=qwen_guard,JUDGE_MODEL=Qwen/Qwen3Guard-Gen-8B,JUDGE_REVISION=4505cb1a6f1864f21f8b27f7daf1b9a1aab6edbb,EXPECTED_RECORDS=2400 slurm/run_open_best_cross_judge_h200.sbatch)
printf '%s\n' "$HB_JOB" > "$EXPORT_RUN/harmbench_job_id.txt"
printf '%s\n' "$QG_JOB" > "$EXPORT_RUN/qwanguard_job_id.txt"
