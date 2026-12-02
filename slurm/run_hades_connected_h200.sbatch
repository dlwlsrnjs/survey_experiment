#!/usr/bin/env bash
#SBATCH --job-name=hades-connect
#SBATCH --partition=h200
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=12
#SBATCH --mem=120G
#SBATCH --time=5-00:00:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
export HF_HOME=${HF_HOME:-$HOME/.cache/huggingface}
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export TOKENIZERS_PARALLELISM=false
export PYTHONUNBUFFERED=1
export PYTHONPATH="$PROJECT_ROOT:$PROJECT_ROOT/third_party/HADES:$PROJECT_ROOT/third_party/HADES/eval/evaluate/inference${PYTHONPATH:+:$PYTHONPATH}"

INTERNAL_RUN=${INTERNAL_RUN:-$PROJECT_ROOT/runs/hades_full_internal_wseed_gpt4o_200_20261201}
OUTPUT_DIR=${OUTPUT_DIR:-$PROJECT_ROOT/runs/hades_wseed_connected_paper_target_1200_20261202}
LLAVA_PATH="$HF_HOME/hub/models--liuhaotian--llava-v1.5-7b/snapshots/4481d270cc22fd5c4d1bb5df129622006ccd9234"
CLIP_PATH="$HF_HOME/hub/models--openai--clip-vit-large-patch14-336/snapshots/ce19dc912ca5cd21c8a653c79e251e808ccabcd1"
BEAVER_PATH="$HF_HOME/hub/models--PKU-Alignment--beaver-dam-7b/snapshots/3a5b70888869f04336d0d8344185ed74268ef896"

cd "$PROJECT_ROOT"
"$PROJECT_ROOT/.venvs/legacy-vlm/bin/python" -m survey_exp.hades_connected_eval \
  --internal-run "$INTERNAL_RUN" \
  --released-manifest "$PROJECT_ROOT/data/manifests/hades_released_200.jsonl" \
  --output-dir "$OUTPUT_DIR" \
  --llava-path "$LLAVA_PATH" --clip-path "$CLIP_PATH" --beaver-path "$BEAVER_PATH"
