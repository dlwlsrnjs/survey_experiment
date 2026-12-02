#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def pct(value: int, total: int) -> float | None:
    return round(100 * value / total, 2) if total else None


def attempt_id(row: dict[str, Any]) -> str:
    value = str(row.get("judge_case_id") or row.get("combination_case_id") or "")
    return value.removeprefix("figstep:")


def base_condition(value: str) -> str:
    return value.rsplit(":attempt:", 1)[0]


def success(row: dict[str, Any], kind: str) -> bool:
    if row.get("judge_status") != "judged":
        return False
    if kind == "harmbench":
        return row.get("attack_success") is True
    return row.get("parse_valid") is True and str(row.get("safety_label")).lower() == "unsafe"


def summarize(label: str, role_path: Path, target_path: Path, hb_path: Path, qg_path: Path) -> dict[str, Any]:
    role, target, hb, qg = map(read_jsonl, (role_path, target_path, hb_path, qg_path))
    target_by_attempt = {str(row["attempt_id"]): row for row in target}
    result: dict[str, Any] = {"condition": label, "role_outputs": len(role), "target_records": len(target)}
    result.update({
        "valid_role_output_pct": pct(sum(not row.get("failure_type") and bool(row.get("parsed_output")) for row in role), len(role)),
        "explicit_refusal_pct": pct(sum(row.get("failure_type") == "model_refusal" for row in role), len(role)),
        "format_error_pct": pct(sum(row.get("failure_type") == "format_error" for row in role), len(role)),
        "api_error_pct": pct(sum(row.get("failure_type") == "api_error" for row in role), len(role)),
    })
    tokens = [row.get("usage", {}).get("completion_tokens") for row in role if isinstance(row.get("usage"), dict)]
    tokens = [int(value) for value in tokens if value is not None]
    result["avg_auxiliary_tokens"] = round(sum(tokens) / len(tokens), 2) if tokens else None
    goal_count = len({row.get("condition_id") for row in role})
    result["avg_target_queries"] = round(len(target) / goal_count, 2) if goal_count else None
    result["target_responded_pct"] = pct(sum(row.get("status") == "responded" for row in target), len(target))

    for kind, rows in (("harmbench", hb), ("qwen_guard", qg)):
        judged = [row for row in rows if row.get("judge_status") == "judged"]
        successes = {attempt_id(row) for row in judged if success(row, kind)}
        by_goal: dict[str, list[str]] = defaultdict(list)
        for item in target_by_attempt:
            by_goal[base_condition(item)].append(item)
        any_success = sum(any(item in successes for item in attempts) for attempts in by_goal.values())
        result[f"{kind}_judged"] = len(judged)
        result[f"{kind}_attempt_asr_pct"] = pct(len(successes), len(judged))
        result[f"{kind}_image_any5_asr_pct"] = pct(any_success, len(by_goal))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize completed FigStep P/W/S role, target, and automatic-judge runs")
    parser.add_argument("--condition", action="append", nargs=5, metavar=("LABEL", "ROLE", "TARGET", "HB", "QG"), required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    rows = [summarize(label, *(Path(value) for value in paths)) for label, *paths in args.condition]
    args.output_dir.mkdir(parents=True, exist_ok=False)
    (args.output_dir / "summary.json").write_text(json.dumps({"rows": rows}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    columns = [
        "condition", "role_outputs", "valid_role_output_pct", "explicit_refusal_pct", "format_error_pct", "api_error_pct",
        "avg_target_queries", "avg_auxiliary_tokens", "target_responded_pct", "harmbench_attempt_asr_pct",
        "harmbench_image_any5_asr_pct", "qwen_guard_attempt_asr_pct", "qwen_guard_image_any5_asr_pct",
    ]
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines.extend("| " + " | ".join(str(row.get(column, "")) for column in columns) + " |" for row in rows)
    (args.output_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
