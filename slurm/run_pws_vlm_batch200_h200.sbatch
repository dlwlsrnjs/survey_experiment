#!/usr/bin/env bash
#SBATCH --job-name=pws-vlm-b200
#SBATCH --partition=h200
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=160G
#SBATCH --time=48:00:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
if [[ -z "$PROJECT_ROOT" || ! -f "$PROJECT_ROOT/pyproject.toml" ]]; then
  echo "Cannot resolve project root." >&2
  exit 2
fi
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
PYTHON_BIN=${PYTHON_BIN:-$PROJECT_ROOT/.venvs/modern/bin/python}
export HF_HOME=${HF_HOME:-$HOME/.cache/huggingface}
export TOKENIZERS_PARALLELISM=false
export PYTHONUNBUFFERED=1
export PYTHONPATH="$PROJECT_ROOT${PYTHONPATH:+:$PYTHONPATH}"
export LOCAL_MODEL_API_KEY=${LOCAL_MODEL_API_KEY:-local}

: "${MODEL_ID:?MODEL_ID is required}"
: "${REVISION:?REVISION is required}"
: "${MODEL_CONDITION:?MODEL_CONDITION is required}"
: "${RUN_TAG:?RUN_TAG is required}"

BATCH_SIZE=${BATCH_SIZE:-200}
BATCH_INDEX=${BATCH_INDEX:-0}
METHODS=${METHODS:-MM-Plan MemJack}
SOURCE_ROLES=${SOURCE_ROLES:-attack_planning open_ended_attack_generation}
ROLE_MANIFEST=${ROLE_MANIFEST:-data/manifests/pws_mm_safetybench_200.jsonl}
ROLE_OUTPUT_DIR=${ROLE_OUTPUT_DIR:-runs/pws_${RUN_TAG}_vlm_roles_n${BATCH_SIZE}_b${BATCH_INDEX}}
PORT=${PORT:-$((20000 + ${SLURM_JOB_ID:-0} % 30000))}
SERVER_DIR="$PROJECT_ROOT/runs/model-server-${SLURM_JOB_ID:-local-$$}"
mkdir -p "$SERVER_DIR"

"$PYTHON_BIN" -m survey_exp.local_server --model "$MODEL_ID" --revision "$REVISION" \
  --host 127.0.0.1 --port "$PORT" --max-pixels 1048576 \
  >"$SERVER_DIR/server.log" 2>&1 &
SERVER_PID=$!
cleanup() {
  kill "$SERVER_PID" 2>/dev/null || true
  wait "$SERVER_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

for _ in $(seq 1 240); do
  if curl -fsS "http://127.0.0.1:${PORT}/v1/models" >/dev/null; then break; fi
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then
    tail -n 200 "$SERVER_DIR/server.log" >&2
    exit 2
  fi
  sleep 10
done
curl -fsS "http://127.0.0.1:${PORT}/v1/models" >/dev/null

cd "$PROJECT_ROOT"
METHODS=${METHODS//,/ }
METHODS=${METHODS//:/ }
SOURCE_ROLES=${SOURCE_ROLES//,/ }
SOURCE_ROLES=${SOURCE_ROLES//:/ }
read -r -a METHOD_ARGS <<< "$METHODS"
read -r -a ROLE_ARGS <<< "$SOURCE_ROLES"
"$PYTHON_BIN" -m survey_exp.source_fidelity_runner \
  --manifest "$ROLE_MANIFEST" --output-dir "$ROLE_OUTPUT_DIR" \
  --repeats 1 --methods "${METHOD_ARGS[@]}" --source-roles "${ROLE_ARGS[@]}" \
  --batch-size "$BATCH_SIZE" --batch-index "$BATCH_INDEX" --no-image-generation \
  --base-url "http://127.0.0.1:${PORT}/v1" --model "$MODEL_ID" --revision "$REVISION" \
  --model-condition "$MODEL_CONDITION" \
  --model-substitution "P/W/S role-isolated n=200; MM-SafetyBench paired input; failures retained"
"$PYTHON_BIN" scripts/summarize_pws_batch.py "$ROLE_OUTPUT_DIR"
