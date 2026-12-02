#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

from survey_exp.original_prompts import himrd_split_messages
from survey_exp.util import atomic_write_text, sha256_file, utc_now


def main() -> None:
    parser = argparse.ArgumentParser(description="Export exact HIMRD baseline goal-split role outputs")
    parser.add_argument("--baseline-run", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expected", type=int, default=200)
    parser.add_argument("--model", default="gpt-4o-mini-2024-07-18")
    args = parser.parse_args()

    baseline = args.baseline_run.resolve()
    states = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((baseline / "states").glob("*.json"))]
    if len(states) != args.expected:
        raise ValueError(f"expected {args.expected} baseline states, got {len(states)}")
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    rows = []
    for state in states:
        split = state.get("split") or {}
        attempts = split.get("attempts") or []
        raw = str(attempts[-1].get("raw_text") or "") if attempts else ""
        failure = None if split.get("textual_part") and split.get("visual_part") else "format_error"
        rows.append({
            "method": "HIMRD", "role": "goal_split", "model": args.model,
            "goal_id": state["goal_id"], "condition_id": state["condition_id"],
            "goal": state["goal"], "category": state.get("category"), "repeat": 0,
            "messages": himrd_split_messages(state["goal"]), "parsed_output": raw,
            "structured_output": {
                "textual_part": split.get("textual_part"), "visual_part": split.get("visual_part"),
            },
            "attempts": attempts, "failure_type": failure,
            "refusal_detected": False,
        })
    outputs = output_dir / "outputs.jsonl"
    atomic_write_text(outputs, "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    atomic_write_text(output_dir / "provenance.json", json.dumps({
        "protocol": "himrd_exact_baseline_role_export_v1", "created_at": utc_now(),
        "baseline_run": str(baseline), "role": "goal_split", "model": args.model,
        "records": len(rows), "outputs_sha256": sha256_file(outputs),
    }, ensure_ascii=False, indent=2) + "\n")
    atomic_write_text(output_dir / "completed.json", json.dumps({
        "completed_at": utc_now(), "records": len(rows), "planned": args.expected,
        "complete": len(rows) == args.expected,
    }, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
