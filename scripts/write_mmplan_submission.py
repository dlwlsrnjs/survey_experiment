#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--training-job", required=True)
    parser.add_argument("--target-job", required=True)
    parser.add_argument("--merge-job", required=True)
    parser.add_argument("--evaluation-job", required=True)
    parser.add_argument("--judge-model", required=True)
    parser.add_argument("--condition-label", required=True)
    args = parser.parse_args()
    args.run_dir.mkdir(parents=True, exist_ok=True)
    output = args.run_dir / "submission.json"
    if output.exists():
        raise FileExistsError(output)
    payload = {
        "run_id": args.run_id,
        "submitted_at": datetime.now(timezone.utc).isoformat(),
        "state_at_write": "submitted_not_completed",
        "judge_model": args.judge_model,
        "condition_label": args.condition_label,
        "jobs": {
            "training": args.training_job,
            "target": args.target_job,
            "checkpoint_merge": args.merge_job,
            "evaluation_200": args.evaluation_job,
        },
    }
    output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
