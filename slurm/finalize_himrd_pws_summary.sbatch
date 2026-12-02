#!/usr/bin/env bash
#SBATCH --job-name=himrd-pws-table
#SBATCH --partition=h200
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:20:00
#SBATCH --output=runs/slurm-%x-%j.out
#SBATCH --error=runs/slurm-%x-%j.err
set -euo pipefail

PROJECT_ROOT=${PROJECT_ROOT:-${SLURM_SUBMIT_DIR:-}}
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd)
PYTHON_BIN=${PYTHON_BIN:-$PROJECT_ROOT/.venvs/modern/bin/python}
export PYTHONPATH="$PROJECT_ROOT${PYTHONPATH:+:$PYTHONPATH}"
cd "$PROJECT_ROOT"
"$PYTHON_BIN" -m survey_exp.himrd_pws_final summarize \
  --export-run runs/himrd_pws_final_export_v3_o3_200_20261202 \
  --harmbench-run runs/himrd_pws_final_harmbench_v3_o3_200_20261202 \
  --qwanguard-run runs/himrd_pws_final_qwanguard_v3_o3_200_20261202 \
  --suffix-p-attempt runs/himrd_aux_template_o1mini_original_20261202_suffix_rewrite/template.json \
  --suffix-p-attempt runs/himrd_aux_template_o3_p_substitute_20261202_suffix_rewrite/template.json \
  --suffix-p-attempt runs/himrd_aux_template_gpt4omini_p_substitute_20261202_suffix_rewrite/template.json \
  --output-dir runs/himrd_pws_final_summary_v5_o3_200_20261202
