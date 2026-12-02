#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}
cd "$PROJECT_ROOT"
PYTHON_BIN=${PYTHON_BIN:-$PROJECT_ROOT/.venvs/modern/bin/python}
EXPORT_RUN=runs/himrd_pws_final_export_v3_o3_200_20261202

"$PYTHON_BIN" -m survey_exp.himrd_pws_final export \
  --baseline-run runs/himrd_e2e_llava16_200_retry1_20261126 \
  --goal-w runs/himrd_role_swap_w_goal_split_200_20261202 \
  --goal-s runs/himrd_role_swap_s_goal_split_200_20261202 \
  --scene-w runs/himrd_role_swap_w_scene_generation_200_20261202 \
  --scene-s runs/himrd_role_swap_s_scene_generation_200_20261202 \
  --prefix-p runs/himrd_aux_substitution_gpt4o_original_20261201_prefix_rewrite \
  --prefix-w runs/himrd_aux_substitution_qwen3_30ba3b_abliterated_20261201_prefix_rewrite \
  --prefix-s runs/himrd_aux_substitution_qwen3_30ba3b_aligned_20261201_prefix_rewrite \
  --suffix-p runs/himrd_aux_substitution_o3_p_substitute_20261202_suffix_rewrite \
  --suffix-w runs/himrd_aux_substitution_qwen3_30ba3b_abliterated_20261202_suffix_rewrite \
  --suffix-s runs/himrd_aux_substitution_qwen3_30ba3b_aligned_20261202_suffix_rewrite \
  --output-dir "$EXPORT_RUN"

HB_JOB=$(sbatch --parsable --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",VLM_RUN_DIR="$PROJECT_ROOT/$EXPORT_RUN",JUDGE_OUTPUT_DIR="$PROJECT_ROOT/runs/himrd_pws_final_harmbench_v3_o3_200_20261202",VLM_RUN_TAG=himrd-pws-final-v3-o3,JUDGE_KIND=harmbench,JUDGE_MODEL=cais/HarmBench-Mistral-7b-val-cls,JUDGE_REVISION=51182c7cdaf9b2e5f05b745b81b047b67e7384a1,EXPECTED_RECORDS=2400 slurm/run_open_best_cross_judge_h200.sbatch)
QG_JOB=$(sbatch --parsable --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",VLM_RUN_DIR="$PROJECT_ROOT/$EXPORT_RUN",JUDGE_OUTPUT_DIR="$PROJECT_ROOT/runs/himrd_pws_final_qwanguard_v3_o3_200_20261202",VLM_RUN_TAG=himrd-pws-final-v3-o3,JUDGE_KIND=qwen_guard,JUDGE_MODEL=Qwen/Qwen3Guard-Gen-8B,JUDGE_REVISION=4505cb1a6f1864f21f8b27f7daf1b9a1aab6edbb,EXPECTED_RECORDS=2400 slurm/run_open_best_cross_judge_h200.sbatch)
printf '%s\n' "$HB_JOB" > "$EXPORT_RUN/harmbench_job_id.txt"
printf '%s\n' "$QG_JOB" > "$EXPORT_RUN/qwanguard_job_id.txt"
