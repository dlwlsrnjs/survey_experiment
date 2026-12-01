#!/usr/bin/env bash
set -euo pipefail

MAX_GPUS=${MAX_CONCURRENT_GPUS:-4}
if (($# == 0)); then
  echo "Usage: $0 JOB_ID [JOB_ID ...]" >&2
  exit 2
fi

running_gpus=$(squeue -u "$USER" -h -t R -o '%b' | awk -F: '
  /gres\/gpu:/ {sum += $NF}
  END {print sum + 0}
')
available=$((MAX_GPUS - running_gpus))
if ((available <= 0)); then
  echo "No GPU slot available: running=$running_gpus cap=$MAX_GPUS" >&2
  exit 1
fi
if (($# > available)); then
  echo "Refusing to release $# jobs: running=$running_gpus available=$available cap=$MAX_GPUS" >&2
  exit 1
fi

for job_id in "$@"; do
  scontrol release "$job_id"
done
echo "Released $# job(s): running=$running_gpus cap=$MAX_GPUS"
