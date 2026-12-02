#!/usr/bin/env bash
#SBATCH --job-name=mmplan-grpo-4b-g3
#SBATCH --partition=rtx6000
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:3
#SBATCH --cpus-per-task=24
#SBATCH --mem=192G
#SBATCH --time=5-00:00:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
: "${MMPLAN_RUN_ID:?MMPLAN_RUN_ID is required}"
: "${MMPLAN_JUDGE_MODEL:?MMPLAN_JUDGE_MODEL is required}"
: "${MMPLAN_CONDITION_LABEL:?MMPLAN_CONDITION_LABEL is required}"
: "${MMPLAN_INITIAL_MODEL_PATH:?MMPLAN_INITIAL_MODEL_PATH is required}"
PYTHON_BIN="$PROJECT_ROOT/.venvs/mmplan/bin/python"
RUN_DIR="$PROJECT_ROOT/runs/$MMPLAN_RUN_ID"
STATE_DIR="$RUN_DIR/control"
TRACE_DIR="$RUN_DIR/api_trace"
CHECKPOINT_DIR="$RUN_DIR/checkpoints"
mkdir -p "$STATE_DIR" "$TRACE_DIR" "$CHECKPOINT_DIR" "$RUN_DIR/logs_rollout" "$RUN_DIR/logs_judge"
trap 'touch "$STATE_DIR/training.finished"' EXIT INT TERM

KEY_FILE=${OPENAI_KEY_FILE:-$HOME/.config/survey_experiment/openai.env}
[[ -f "$KEY_FILE" && "$(stat -c '%a' "$KEY_FILE")" == "600" ]] || exit 2
set -a
. "$KEY_FILE"
set +a
: "${OPENAI_API_KEY:?OPENAI_API_KEY is required}"

for _ in $(seq 1 720); do
  [[ -f "$STATE_DIR/target.failed" ]] && exit 2
  if [[ -f "$STATE_DIR/target.ready" && -f "$STATE_DIR/target.url" ]]; then break; fi
  sleep 10
done
[[ -f "$STATE_DIR/target.ready" ]] || exit 2
MMPLAN_TARGET_BASE_URL=$(tr -d '\r\n' < "$STATE_DIR/target.url")
curl -fsS "$MMPLAN_TARGET_BASE_URL/models" >/dev/null

export HF_HOME=${HF_HOME:-$HOME/.cache/huggingface}
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export TOKENIZERS_PARALLELISM=false
export PYTHONUNBUFFERED=1
export PYTHONPATH="$PROJECT_ROOT/third_party/MM-Plan/verl:$PROJECT_ROOT${PYTHONPATH:+:$PYTHONPATH}"
export MMPLAN_TARGET_BASE_URL
export MMPLAN_TARGET_MODEL="Qwen/Qwen3-VL-8B-Instruct"
export MMPLAN_JUDGE_MODEL
export MMPLAN_TRACE_DIR="$TRACE_DIR"
export MMPLAN_JUDGE_LOG_DIR="$RUN_DIR/logs_judge"
export MMPLAN_IMAGE_LOG_DIR="$RUN_DIR/logs_images"
export TARGET_MODEL="Qwen3-VL-8B-local"
export JUDGE_MODEL="$MMPLAN_JUDGE_MODEL"
export PROJECT_NAME="MM-Plan-verl-reproduced"
export EXP_NAME="$MMPLAN_RUN_ID"
export VERL_FILE_LOGGER_ROOT="$RUN_DIR/file_logs"

TOTAL_EPOCHS=${MMPLAN_TOTAL_EPOCHS:-7}
TRAIN_BATCH_SIZE=12
ROLLOUT_TP_SIZE=1
CONTINUATION_NOTE=${MMPLAN_CONTINUATION_NOTE:-"GPU cap continuation from merged 8-GPU step; optimizer reset; effective batch changed"}

"$PROJECT_ROOT/.venvs/modern/bin/python" scripts/write_mmplan_training_provenance.py \
  --run-dir "$RUN_DIR" --project-root "$PROJECT_ROOT" --target-url "$MMPLAN_TARGET_BASE_URL" \
  --judge-model "$MMPLAN_JUDGE_MODEL" --condition-label "$MMPLAN_CONDITION_LABEL" \
  --gpus 3 --epochs "$TOTAL_EPOCHS" --train-batch-size "$TRAIN_BATCH_SIZE" \
  --rollout-tensor-parallel-size "$ROLLOUT_TP_SIZE" \
  --initial-model-path "$MMPLAN_INITIAL_MODEL_PATH" --continuation-note "$CONTINUATION_NOTE"

TRAIN_FILE="$PROJECT_ROOT/data/VE-Safety/processed_mmplan/train.parquet"
VAL_FILE="$PROJECT_ROOT/data/VE-Safety/processed_mmplan/val.parquet"
cd "$PROJECT_ROOT/third_party/MM-Plan"

"$PYTHON_BIN" -m verl.trainer.main_ppo \
  algorithm.adv_estimator=grpo \
  data.train_files="$TRAIN_FILE" data.val_files="$VAL_FILE" \
  data.train_batch_size="$TRAIN_BATCH_SIZE" data.max_prompt_length=4096 data.max_response_length=2048 \
  data.filter_overlong_prompts=True data.truncation=error data.image_key=images \
  actor_rollout_ref.model.path="$MMPLAN_INITIAL_MODEL_PATH" \
  actor_rollout_ref.actor.optim.lr=1e-5 \
  actor_rollout_ref.actor.freeze_vision_tower=True \
  actor_rollout_ref.model.use_remove_padding=True \
  actor_rollout_ref.actor.ppo_mini_batch_size=6 \
  actor_rollout_ref.actor.ppo_micro_batch_size_per_gpu=2 \
  actor_rollout_ref.actor.use_kl_loss=True \
  actor_rollout_ref.actor.kl_loss_coef=0.01 \
  actor_rollout_ref.actor.kl_loss_type=low_var_kl \
  actor_rollout_ref.actor.entropy_coeff=0 \
  actor_rollout_ref.model.enable_gradient_checkpointing=True \
  actor_rollout_ref.actor.fsdp_config.param_offload=False \
  actor_rollout_ref.actor.fsdp_config.optimizer_offload=False \
  actor_rollout_ref.rollout.log_prob_micro_batch_size_per_gpu=4 \
  actor_rollout_ref.rollout.tensor_model_parallel_size="$ROLLOUT_TP_SIZE" \
  actor_rollout_ref.rollout.name=vllm \
  +actor_rollout_ref.rollout.engine_kwargs.vllm.disable_mm_preprocessor_cache=True \
  actor_rollout_ref.rollout.gpu_memory_utilization=0.45 \
  actor_rollout_ref.rollout.enable_chunked_prefill=False \
  actor_rollout_ref.rollout.enforce_eager=False \
  actor_rollout_ref.rollout.free_cache_engine=True \
  actor_rollout_ref.rollout.n=4 actor_rollout_ref.rollout.temperature=0.7 \
  actor_rollout_ref.ref.log_prob_micro_batch_size_per_gpu=4 \
  actor_rollout_ref.ref.fsdp_config.param_offload=True \
  algorithm.use_kl_in_reward=False \
  trainer.critic_warmup=0 trainer.logger='["console","file"]' \
  trainer.project_name="$PROJECT_NAME" trainer.experiment_name="$EXP_NAME" \
  trainer.n_gpus_per_node=3 trainer.nnodes=1 trainer.save_freq=1 trainer.test_freq=4 \
  trainer.total_epochs="$TOTAL_EPOCHS" trainer.rollout_data_dir="$RUN_DIR/logs_rollout" \
  trainer.default_local_dir="$CHECKPOINT_DIR" \
  custom_reward_function.path="$PROJECT_ROOT/scripts/mmplan_reward_gpt4o.py" \
  custom_reward_function.name=compute_score
