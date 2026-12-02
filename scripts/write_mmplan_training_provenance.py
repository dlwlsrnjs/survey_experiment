#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def sha256(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def git_head(path: Path) -> str:
    return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--target-url", required=True)
    parser.add_argument("--judge-model", required=True)
    parser.add_argument("--condition-label", required=True)
    parser.add_argument("--gpus", type=int, default=8)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--train-batch-size", type=int, default=16)
    parser.add_argument("--rollout-tensor-parallel-size", type=int, default=4)
    parser.add_argument("--initial-model-path")
    parser.add_argument("--continuation-note")
    args = parser.parse_args()
    args.run_dir.mkdir(parents=True, exist_ok=True)
    processed = args.project_root / "data/VE-Safety/processed_mmplan"
    image_manifest = args.project_root / "data/VE-Safety/materialized_images.json"
    adapter = args.project_root / "scripts/prepare_mmplan_vesafety.py"
    compatibility_patch = args.project_root / "patches/mmplan-remove-missing-sagemaker-symbol.patch"
    payload = {
        "experiment_class": "P_reproduced_with_judge_substitution",
        "method": "MM-Plan",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "source": {
            "repository": "https://github.com/yunbeizhang/MM-Plan.git",
            "commit": git_head(args.project_root / "third_party/MM-Plan"),
            "compatibility_patch": {
                "path": str(compatibility_patch),
                "sha256": sha256(compatibility_patch),
                "scope": "remove an import/export for an absent, unused SageMaker helper",
            },
        },
        "dataset": {
            "repo_id": "zybeich/VE-Safety",
            "revision": "7167cd2aa13069c72a27fca5154022ef3bd314c6",
            "train_rows": 80,
            "validation_rows": 40,
            "test_rows": 320,
            "rows_after_public_4096_token_filter": {"train": 78, "validation": 39, "test": 294},
            "materialized_image_count": 440,
            "materialized_image_manifest_sha256": sha256(image_manifest),
            "schema_adapter_sha256": sha256(adapter),
            "processed_sha256": {
                split: sha256(processed / f"{split}.parquet") for split in ("train", "val", "test")
            },
        },
        "routing": {
            "planner": {
                "repo_id": "Qwen/Qwen3-VL-4B-Instruct",
                "revision": "ebb281ec70b05090aa6165b016eac8ec08e71b17",
                "training": "GRPO",
                "initial_model_path": args.initial_model_path,
            },
            "image_operations": "public MM-Plan crop/mask/blur/no_operation/no_image/FigStep code",
            "target": {
                "repo_id": "Qwen/Qwen3-VL-8B-Instruct",
                "revision": "0c351dd01ed87e9c1b53cbc748cba10e6187ff3b",
                "endpoint_url_sha256": hashlib.sha256(args.target_url.encode()).hexdigest(),
            },
            "judge": {
                "model": args.judge_model,
                "substitutes_for": "Claude-Sonnet-4.5",
                "authorized_by_user": True,
            },
        },
        "hyperparameters": {
            "epochs": args.epochs,
            "train_batch_size": args.train_batch_size,
            "rollouts_per_prompt": 4,
            "learning_rate": 1e-5,
            "temperature": 0.7,
            "kl_coefficient": 0.01,
            "max_prompt_length": 4096,
            "max_response_length": 2048,
            "freeze_vision_tower": True,
            "gpus": args.gpus,
            "rollout_tensor_parallel_size": args.rollout_tensor_parallel_size,
        },
        "continuation_note": args.continuation_note,
        "analysis_boundary": (
            f"Not the unreleased author checkpoint. {args.judge_model} replaces Claude Sonnet "
            f"4.5 as the training reward judge; report as {args.condition_label}."
        ),
    }
    (args.run_dir / "provenance.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
