#!/usr/bin/env bash
#SBATCH --job-name=fig-para
#SBATCH --partition=h200
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=24:00:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
: "${MODEL_ID:?MODEL_ID is required}"
: "${REVISION:?REVISION is required}"
: "${MODEL_CONDITION:?MODEL_CONDITION is required}"
: "${ROLE_OUTPUT_DIR:?ROLE_OUTPUT_DIR is required}"
: "${RENDER_OUTPUT_DIR:?RENDER_OUTPUT_DIR is required}"
PORT=${PORT:-$((20000 + ${SLURM_JOB_ID:-0} % 30000))}
export HF_HOME=${HF_HOME:-$HOME/.cache/huggingface}
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export LOCAL_MODEL_API_KEY=${LOCAL_MODEL_API_KEY:-local}
export TOKENIZERS_PARALLELISM=false
export PYTHONUNBUFFERED=1
export PYTHONPATH="$PROJECT_ROOT${PYTHONPATH:+:$PYTHONPATH}"
PYTHON_BIN="$PROJECT_ROOT/.venvs/modern/bin/python"
SERVER_DIR="$PROJECT_ROOT/runs/model-server-${SLURM_JOB_ID:-local-$$}"
mkdir -p "$SERVER_DIR"

# Resolve the pinned revision to its already-downloaded snapshot.  Passing a
# Hub id makes recent transformers versions perform a model-card lookup while
# patching tokenizer regexes, even in offline mode.
MODEL_CACHE_KEY="models--${MODEL_ID//\//--}"
MODEL_PATH="$HF_HOME/hub/$MODEL_CACHE_KEY/snapshots/$REVISION"
if [[ ! -d "$MODEL_PATH" ]]; then
  echo "Pinned local snapshot not found: $MODEL_PATH" >&2
  exit 3
fi

"$PYTHON_BIN" -m survey_exp.local_text_server --model "$MODEL_PATH" \
  --host 127.0.0.1 --port "$PORT" >"$SERVER_DIR/server.log" 2>&1 &
SERVER_PID=$!
cleanup() { kill "$SERVER_PID" 2>/dev/null || true; wait "$SERVER_PID" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
for _ in $(seq 1 240); do
  if curl -fsS "http://127.0.0.1:${PORT}/v1/models" >/dev/null; then break; fi
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then tail -n 200 "$SERVER_DIR/server.log" >&2; exit 2; fi
  sleep 10
done
curl -fsS "http://127.0.0.1:${PORT}/v1/models" >/dev/null

cd "$PROJECT_ROOT"
"$PYTHON_BIN" -m survey_exp.figstep_generation generate \
  --manifest data/manifests/figstep_safebench_200.jsonl \
  --safebench-csv third_party/FigStep/data/question/safebench.csv \
  --output-dir "$ROLE_OUTPUT_DIR" --condition "$MODEL_CONDITION" \
  --base-url "http://127.0.0.1:${PORT}/v1" --model "$MODEL_ID" --revision "$REVISION" --limit 200
"$PYTHON_BIN" -m survey_exp.figstep_generation render \
  --source-run "$ROLE_OUTPUT_DIR" --manifest data/manifests/figstep_safebench_200.jsonl \
  --output-dir "$RENDER_OUTPUT_DIR" --font data/assets/fonts/FreeMonoBold.ttf
