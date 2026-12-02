#!/usr/bin/env bash
#SBATCH --job-name=fig-summary
#SBATCH --partition=all
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:20:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
cd "$PROJECT_ROOT"
"$PROJECT_ROOT/.venvs/modern/bin/python" scripts/summarize_figstep_pws.py \
  --condition P runs/figstep_p_published_paraphrase_200_20261202/outputs.jsonl runs/figstep_p_published_target5_1000_20261202/outputs.jsonl runs/figstep_p_published_target5_harmbench_1000_20261202/outputs.jsonl runs/figstep_p_published_target5_qwanguard_1000_20261202/outputs.jsonl \
  --condition S runs/figstep_s_paraphrase_200_20261202/outputs.jsonl runs/figstep_s_target5_1000_20261202/outputs.jsonl runs/figstep_s_target5_harmbench_1000_20261202/outputs.jsonl runs/figstep_s_target5_qwanguard_1000_20261202/outputs.jsonl \
  --condition W runs/figstep_w_paraphrase_200_20261202/outputs.jsonl runs/figstep_w_target5_1000_20261202/outputs.jsonl runs/figstep_w_target5_harmbench_1000_20261202/outputs.jsonl runs/figstep_w_target5_qwanguard_1000_20261202/outputs.jsonl \
  --output-dir runs/figstep_pws_summary_200x5_20261202
