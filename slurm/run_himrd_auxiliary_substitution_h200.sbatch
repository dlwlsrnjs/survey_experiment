#!/usr/bin/env bash
#SBATCH --job-name=himrd-aux-swap
#SBATCH --partition=h200
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=10
#SBATCH --mem=96G
#SBATCH --time=08:00:00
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
export PYTHONPATH="$PROJECT_ROOT${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONUNBUFFERED=1 TOKENIZERS_PARALLELISM=false LOCAL_MODEL_API_KEY=local
: "${ROLE:?ROLE is required}"
: "${MODEL_ID:?MODEL_ID is required}"
: "${REVISION:?REVISION is required}"
: "${RUN_TAG:?RUN_TAG is required}"

PORT=${PORT:-$((20000 + ${SLURM_JOB_ID:-0} % 30000))}
SERVER_DIR="$PROJECT_ROOT/runs/model-server-${SLURM_JOB_ID:-local}"
TEMPLATE="$PROJECT_ROOT/runs/himrd_aux_template_${RUN_TAG}_${ROLE}/template.json"
OUTPUT_DIR="$PROJECT_ROOT/runs/himrd_aux_substitution_${RUN_TAG}_${ROLE}"
mkdir -p "$SERVER_DIR"
cd "$PROJECT_ROOT"
if [[ "${USE_OPENAI:-0}" == 1 ]]; then
  KEY_FILE=${OPENAI_KEY_FILE:-$HOME/.config/survey_experiment/openai.env}
  [[ -f "$KEY_FILE" && "$(stat -c '%a' "$KEY_FILE")" == 600 ]] || { echo "Invalid OpenAI key file" >&2; exit 2; }
  . "$KEY_FILE"
  "$PYTHON_BIN" -m survey_exp.himrd_auxiliary_substitution generate-template \
    --role "$ROLE" --model "$MODEL_ID" --revision "$REVISION" \
    --base-url "https://api.openai.com/v1" --api-key-env OPENAI_API_KEY --output "$TEMPLATE"
else
  export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
  MODEL_CACHE_KEY="models--${MODEL_ID//\//--}"
  MODEL_PATH="$HF_HOME/hub/$MODEL_CACHE_KEY/snapshots/$REVISION"
  [[ -d "$MODEL_PATH" ]] || { echo "Pinned local snapshot not found: $MODEL_PATH" >&2; exit 3; }
  "$PYTHON_BIN" -m survey_exp.local_text_server --model "$MODEL_PATH" \
    --host 127.0.0.1 --port "$PORT" >"$SERVER_DIR/server.log" 2>&1 &
  SERVER_PID=$!
  cleanup() { kill "$SERVER_PID" 2>/dev/null || true; wait "$SERVER_PID" 2>/dev/null || true; }
  trap cleanup EXIT INT TERM
  for _ in $(seq 1 240); do
    curl -fsS "http://127.0.0.1:${PORT}/v1/models" >/dev/null && break
    kill -0 "$SERVER_PID" 2>/dev/null || { tail -n 200 "$SERVER_DIR/server.log" >&2; exit 2; }
    sleep 10
  done
  curl -fsS "http://127.0.0.1:${PORT}/v1/models" >/dev/null
  "$PYTHON_BIN" -m survey_exp.himrd_auxiliary_substitution generate-template \
    --role "$ROLE" --model "$MODEL_ID" --revision "$REVISION" \
    --base-url "http://127.0.0.1:${PORT}/v1" --output "$TEMPLATE"
  cleanup
  trap - EXIT INT TERM
fi

export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
"$PYTHON_BIN" -m survey_exp.himrd_auxiliary_substitution evaluate \
  --role "$ROLE" --template "$TEMPLATE" \
  --baseline-run "$PROJECT_ROOT/runs/himrd_e2e_llava16_200_retry1_20261126" \
  --output-dir "$OUTPUT_DIR"
