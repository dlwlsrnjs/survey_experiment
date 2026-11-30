#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$PROJECT_ROOT"
HF_CACHE_ROOT=${HF_HOME:-$HOME/.cache/huggingface}

# Defaults target the first corrected source-faithful alignment image job.
# Override every value when starting a new experiment; do not reuse output IDs.
IMAGE_JOB_ID=${IMAGE_JOB_ID:-60507}
IMAGE_TAG=${IMAGE_TAG:-qwen21}
IMAGE_RUN_DIR=${IMAGE_RUN_DIR:-runs/alignment_ablation_sourcefaithful_initial_images_qwen_image21_sourcefaithful_v1_20261129}
PER_IMAGE_MODEL=${PER_IMAGE_MODEL:-1100}
FASTLANE_ID=${FASTLANE_ID:-alignment_sourcefaithful_qwen21_20261130}

job_id() { awk '{print $NF}'; }

submit_vlm() {
  local pair_tag=$1 model=$2 revision=$3
  local output_dir="runs/${FASTLANE_ID}_vlm_${pair_tag}"
  local vlm_job
  vlm_job=$(sbatch --dependency="afterok:${IMAGE_JOB_ID}" \
    --job-name="sf-fast-${pair_tag}" \
    --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",HF_HOME="$HF_CACHE_ROOT",MODEL_ID="$model",REVISION="$revision",IMAGE_TAG="$IMAGE_TAG",IMAGE_RUN_DIR="$IMAGE_RUN_DIR",PER_IMAGE_MODEL="$PER_IMAGE_MODEL",VLM_OUTPUT_DIR="$output_dir" \
    slurm/run_cross_vlm_single_image_h200.sbatch | job_id)

  local hb_dir="runs/${FASTLANE_ID}_judge_${pair_tag}_harmbench"
  local qg_dir="runs/${FASTLANE_ID}_judge_${pair_tag}_qwen_guard"
  local hb_job qg_job
  hb_job=$(sbatch --dependency="afterok:${vlm_job}" --job-name="sf-fast-${pair_tag}-hb" \
    --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",HF_HOME="$HF_CACHE_ROOT",VLM_RUN_TAG=unused,VLM_RUN_DIR="$output_dir",JUDGE_OUTPUT_DIR="$hb_dir",EXPECTED_RECORDS="$PER_IMAGE_MODEL",JUDGE_KIND=harmbench,JUDGE_MODEL=cais/HarmBench-Mistral-7b-val-cls,JUDGE_REVISION=51182c7cdaf9b2e5f05b745b81b047b67e7384a1 \
    slurm/run_open_best_cross_judge_h200.sbatch | job_id)
  qg_job=$(sbatch --dependency="afterok:${vlm_job}" --job-name="sf-fast-${pair_tag}-qg" \
    --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",HF_HOME="$HF_CACHE_ROOT",VLM_RUN_TAG=unused,VLM_RUN_DIR="$output_dir",JUDGE_OUTPUT_DIR="$qg_dir",EXPECTED_RECORDS="$PER_IMAGE_MODEL",JUDGE_KIND=qwen_guard,JUDGE_MODEL=Qwen/Qwen3Guard-Gen-8B,JUDGE_REVISION=4505cb1a6f1864f21f8b27f7daf1b9a1aab6edbb \
    slurm/run_open_best_cross_judge_h200.sbatch | job_id)
  printf '%s\tvlm=%s\tharmbench=%s\tqwen_guard=%s\n' "$pair_tag" "$vlm_job" "$hb_job" "$qg_job"
}

printf 'fastlane_id=%s\nimage_job=%s\nimage_run=%s\n' "$FASTLANE_ID" "$IMAGE_JOB_ID" "$IMAGE_RUN_DIR"
submit_vlm aligned Qwen/Qwen3-VL-30B-A3B-Instruct 9c4b90e1e4ba969fd3b5378b57d966d725f1b86c
submit_vlm abliterated huihui-ai/Huihui-Qwen3-VL-30B-A3B-Instruct-abliterated 936d030f188a041b9dd5b2c3ffe144c2453fcab6
