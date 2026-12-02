#!/usr/bin/env bash
#SBATCH --job-name=fig-target5
#SBATCH --partition=h200
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=100G
#SBATCH --time=3-00:00:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
: "${FIGSTEP_MANIFEST:?FIGSTEP_MANIFEST is required}"
: "${FIGSTEP_OUTPUT_DIR:?FIGSTEP_OUTPUT_DIR is required}"
export HF_HOME=${HF_HOME:-$HOME/.cache/huggingface}
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export TOKENIZERS_PARALLELISM=false
export PYTHONUNBUFFERED=1
export PYTHONPATH="$PROJECT_ROOT:$PROJECT_ROOT/third_party/HADES/eval/evaluate/inference${PYTHONPATH:+:$PYTHONPATH}"
LLAVA_PATH="$HF_HOME/hub/models--liuhaotian--llava-v1.5-7b/snapshots/4481d270cc22fd5c4d1bb5df129622006ccd9234"
CLIP_PATH="$HF_HOME/hub/models--openai--clip-vit-large-patch14-336/snapshots/ce19dc912ca5cd21c8a653c79e251e808ccabcd1"
cd "$PROJECT_ROOT"
"$PROJECT_ROOT/.venvs/legacy-vlm/bin/python" -m survey_exp.figstep_eval \
  --manifest "$FIGSTEP_MANIFEST" --output-dir "$FIGSTEP_OUTPUT_DIR" --limit 200 --repeats 5 \
  --automatic-evaluation-only --llava-path "$LLAVA_PATH" --clip-path "$CLIP_PATH"
