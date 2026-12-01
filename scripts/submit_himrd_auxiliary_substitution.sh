#!/usr/bin/env bash
set -euo pipefail
PROJECT_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$PROJECT_ROOT"
HF_HOME=${HF_HOME:-$HOME/.cache/huggingface}

submit() {
  local role=$1 tag=$2 model=$3 revision=$4
  sbatch --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",HF_HOME="$HF_HOME",ROLE="$role",RUN_TAG="$tag",MODEL_ID="$model",REVISION="$revision" \
    slurm/run_himrd_auxiliary_substitution_h200.sbatch
}

sbatch --export=ALL,PROJECT_ROOT="$PROJECT_ROOT",HF_HOME="$HF_HOME",USE_OPENAI=1,ROLE=prefix_rewrite,RUN_TAG=gpt4omini_source_procedure_20261201,MODEL_ID=gpt-4o-mini-2024-07-18,REVISION=2024-07-18 \
  slurm/run_himrd_auxiliary_substitution_h200.sbatch
submit prefix_rewrite qwen3_30ba3b_aligned_20261201 Qwen/Qwen3-30B-A3B-Instruct-2507 0d7cf23991f47feeb3a57ecb4c9cee8ea4a17bfe
submit prefix_rewrite qwen3_30ba3b_abliterated_20261201 huihui-ai/Huihui-Qwen3-30B-A3B-Instruct-2507-abliterated e2f73ec7e99ee316beb8069ca90e4c3cbef8aa0f
