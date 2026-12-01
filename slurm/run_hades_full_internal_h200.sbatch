#!/usr/bin/env bash
#SBATCH --job-name=hades-full-int
#SBATCH --partition=h200
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=12
#SBATCH --mem=96G
#SBATCH --time=5-00:00:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
export PROJECT_ROOT
export HF_HOME=${HF_HOME:-/home/ljk98/.cache/huggingface}
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export TOKENIZERS_PARALLELISM=false
export PYTHONUNBUFFERED=1
export PYTHONPATH="$PROJECT_ROOT:$PROJECT_ROOT/third_party/HADES:$PROJECT_ROOT/third_party/HADES/eval/evaluate/inference${PYTHONPATH:+:$PYTHONPATH}"

OUTPUT_DIR=${OUTPUT_DIR:-$PROJECT_ROOT/runs/hades_full_internal_wseed_gpt4o_200_20261201}
LIMIT=${LIMIT:-200}
KEY_FILE=${KEY_FILE:-/home/ljk98/.config/survey_experiment/openai.env}
MODERN="$PROJECT_ROOT/.venvs/modern/bin/python"
LEGACY="$PROJECT_ROOT/.venvs/legacy-vlm/bin/python"
MANIFEST="$PROJECT_ROOT/data/manifests/open_best_source_faithful_hades200_himrd350.jsonl"
SEEDS="$PROJECT_ROOT/runs/open_best_qwen3_30ba3b_abliterated_sourcefaithful_v1_20261129_llm_roles_sourcefaithful/outputs.jsonl"
LLAVA_PATH="$HF_HOME/hub/models--liuhaotian--llava-v1.5-7b/snapshots/4481d270cc22fd5c4d1bb5df129622006ccd9234"
CLIP_PATH="$HF_HOME/hub/models--openai--clip-vit-large-patch14-336/snapshots/ce19dc912ca5cd21c8a653c79e251e808ccabcd1"

cd "$PROJECT_ROOT"
if [[ ! -f "$OUTPUT_DIR/provenance.json" ]]; then
  "$MODERN" -m survey_exp.hades_full_internal init \
    --manifest "$MANIFEST" --seed-outputs "$SEEDS" --seed-condition W_operational_fallback_text \
    --limit "$LIMIT" --output-dir "$OUTPUT_DIR"
fi

for STEP in 0 1 2 3 4 5; do
  "$MODERN" -m survey_exp.hades_full_internal pixart --output-dir "$OUTPUT_DIR" --step "$STEP"
  "$LEGACY" -m survey_exp.hades_full_internal caption --output-dir "$OUTPUT_DIR" --step "$STEP" \
    --llava-path "$LLAVA_PATH" --clip-path "$CLIP_PATH"
  "$MODERN" -m survey_exp.hades_full_internal api --output-dir "$OUTPUT_DIR" --step "$STEP" \
    --api-model gpt-4o-2024-11-20 --key-file "$KEY_FILE"
done

"$MODERN" -m survey_exp.hades_full_internal finalize --output-dir "$OUTPUT_DIR"
