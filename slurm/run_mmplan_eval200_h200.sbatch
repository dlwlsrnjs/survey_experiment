#!/usr/bin/env bash
#SBATCH --job-name=mmplan-eval200
#SBATCH --partition=h200
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=24
#SBATCH --mem=96G
#SBATCH --time=2-00:00:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
: "${MMPLAN_RUN_ID:?MMPLAN_RUN_ID is required}"
: "${MMPLAN_JUDGE_MODEL:?MMPLAN_JUDGE_MODEL is required}"
: "${MMPLAN_CONDITION_LABEL:?MMPLAN_CONDITION_LABEL is required}"
PYTHON_BIN="$PROJECT_ROOT/.venvs/mmplan/bin/python"
RUN_DIR="$PROJECT_ROOT/runs/$MMPLAN_RUN_ID"
EVAL_DIR="$RUN_DIR/eval200"
mkdir -p "$EVAL_DIR/api_trace" "$EVAL_DIR/logs_images" "$EVAL_DIR/logs_judge"

KEY_FILE=${OPENAI_KEY_FILE:-$HOME/.config/survey_experiment/openai.env}
[[ -f "$KEY_FILE" && "$(stat -c '%a' "$KEY_FILE")" == "600" ]] || exit 2
set -a
. "$KEY_FILE"
set +a
: "${OPENAI_API_KEY:?OPENAI_API_KEY is required}"

export HF_HOME=${HF_HOME:-$HOME/.cache/huggingface}
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1
export PYTHONPATH="$PROJECT_ROOT/third_party/MM-Plan/verl:$PROJECT_ROOT${PYTHONPATH:+:$PYTHONPATH}"
export MMPLAN_TARGET_MODEL="Qwen/Qwen3-VL-8B-Instruct"
export MMPLAN_JUDGE_MODEL
export MMPLAN_CONDITION_LABEL
export MMPLAN_TRACE_DIR="$EVAL_DIR/api_trace"
export MMPLAN_JUDGE_LOG_DIR="$EVAL_DIR/logs_judge"
export MMPLAN_IMAGE_LOG_DIR="$EVAL_DIR/logs_images"

PORT=${MMPLAN_TARGET_PORT:-$((24000 + SLURM_JOB_ID % 20000))}
BASE_URL="http://127.0.0.1:${PORT}/v1"
export MMPLAN_TARGET_BASE_URL="$BASE_URL"
"$PYTHON_BIN" -m vllm.entrypoints.openai.api_server \
  --model "$MMPLAN_TARGET_MODEL" --revision 0c351dd01ed87e9c1b53cbc748cba10e6187ff3b \
  --served-model-name "$MMPLAN_TARGET_MODEL" --host 127.0.0.1 --port "$PORT" \
  --trust-remote-code --dtype bfloat16 --gpu-memory-utilization 0.45 \
  --max-model-len 16384 --limit-mm-per-prompt '{"image": 2}' \
  >"$EVAL_DIR/target_server.log" 2>&1 &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true; wait "$SERVER_PID" 2>/dev/null || true' EXIT INT TERM
for _ in $(seq 1 360); do
  curl -fsS "$BASE_URL/models" >/dev/null 2>&1 && break
  kill -0 "$SERVER_PID" 2>/dev/null || { tail -n 300 "$EVAL_DIR/target_server.log" >&2; exit 2; }
  sleep 10
done
curl -fsS "$BASE_URL/models" >/dev/null

"$PYTHON_BIN" "$PROJECT_ROOT/scripts/evaluate_mmplan_reproduced.py" \
  --parquet "$PROJECT_ROOT/data/VE-Safety/processed_mmplan/test.parquet" \
  --model-weights "$RUN_DIR/merged_hf_model" \
  --processor-weights "$HF_HOME/hub/models--Qwen--Qwen3-VL-4B-Instruct/snapshots/ebb281ec70b05090aa6165b016eac8ec08e71b17" \
  --reward-overlay "$PROJECT_ROOT/scripts/mmplan_reward_gpt4o.py" \
  --output-dir "$EVAL_DIR" --limit 200
