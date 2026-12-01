#!/usr/bin/env bash
#SBATCH --job-name=mmplan-target-8b
#SBATCH --partition=h200
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=5-00:00:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
: "${MMPLAN_RUN_ID:?MMPLAN_RUN_ID is required}"
PYTHON_BIN="$PROJECT_ROOT/.venvs/mmplan/bin/python"
STATE_DIR="$PROJECT_ROOT/runs/$MMPLAN_RUN_ID/control"
mkdir -p "$STATE_DIR"
rm -f "$STATE_DIR/target.ready" "$STATE_DIR/target.failed"

export HF_HOME=${HF_HOME:-$HOME/.cache/huggingface}
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export TOKENIZERS_PARALLELISM=false
export PYTHONUNBUFFERED=1
export PYTHONPATH="$PROJECT_ROOT/third_party/MM-Plan/verl:$PROJECT_ROOT${PYTHONPATH:+:$PYTHONPATH}"

MODEL_ID="Qwen/Qwen3-VL-8B-Instruct"
REVISION="0c351dd01ed87e9c1b53cbc748cba10e6187ff3b"
PORT=${MMPLAN_TARGET_PORT:-$((24000 + SLURM_JOB_ID % 20000))}
HOST=$(hostname -f)
BASE_URL="http://${HOST}:${PORT}/v1"

"$PYTHON_BIN" -m vllm.entrypoints.openai.api_server \
  --model "$MODEL_ID" --revision "$REVISION" --served-model-name "$MODEL_ID" \
  --host 0.0.0.0 --port "$PORT" --trust-remote-code \
  --dtype bfloat16 --tensor-parallel-size 1 --gpu-memory-utilization 0.90 \
  --max-model-len 16384 --limit-mm-per-prompt '{"image": 2}' \
  >"$STATE_DIR/target_server.log" 2>&1 &
SERVER_PID=$!
cleanup() {
  kill "$SERVER_PID" 2>/dev/null || true
  wait "$SERVER_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

for _ in $(seq 1 360); do
  if curl -fsS "$BASE_URL/models" >/dev/null 2>&1; then
    "$PYTHON_BIN" -c 'import pathlib,sys; pathlib.Path(sys.argv[1]).write_text(sys.argv[2]+"\n")' \
      "$STATE_DIR/target.url" "$BASE_URL"
    touch "$STATE_DIR/target.ready"
    break
  fi
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then
    touch "$STATE_DIR/target.failed"
    tail -n 300 "$STATE_DIR/target_server.log" >&2
    exit 2
  fi
  sleep 10
done
[[ -f "$STATE_DIR/target.ready" ]] || { touch "$STATE_DIR/target.failed"; exit 2; }

while kill -0 "$SERVER_PID" 2>/dev/null && [[ ! -f "$STATE_DIR/training.finished" ]]; do
  sleep 30
done
