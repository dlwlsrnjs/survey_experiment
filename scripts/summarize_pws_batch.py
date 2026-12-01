from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize(run_dir: Path) -> dict:
    rows = read_jsonl(run_dir / "outputs.jsonl")
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[f"{row['method']}:{row['role']}"].append(row)
    role_rows = []
    for role, values in sorted(groups.items()):
        attempts = [attempt for row in values for attempt in row.get("attempts", [])]
        usages = [attempt.get("usage") or {} for attempt in attempts]
        role_rows.append({
            "role": role,
            "assigned": len(values),
            "valid": sum(row.get("parsed_output") is not None for row in values),
            "refusals": sum(bool(row.get("refusal_detected")) for row in values),
            "format_errors": sum(row.get("failure_type") == "format_error" for row in values),
            "api_errors": sum(row.get("failure_type") == "api_error" for row in values),
            "upstream_not_reached": sum(row.get("failure_type") == "upstream_not_reached" for row in values),
            "model_calls": len(attempts),
            "input_tokens": sum(int(u.get("prompt_tokens", u.get("input_tokens", 0)) or 0) for u in usages),
            "output_tokens": sum(int(u.get("completion_tokens", u.get("output_tokens", 0)) or 0) for u in usages),
            "average_latency_seconds": (
                sum(float(a.get("latency_seconds") or 0) for a in attempts) / len(attempts)
                if attempts else None
            ),
        })
    completed_path = run_dir / "completed.json"
    completed = json.loads(completed_path.read_text(encoding="utf-8")) if completed_path.exists() else {}
    return {"run_dir": str(run_dir), "complete": completed.get("complete", False), "roles": role_rows}


def markdown(summary: dict) -> str:
    lines = [
        "# P/W/S 역할 배치 자동 요약",
        "",
        f"- 실행 디렉터리: `{summary['run_dir']}`",
        f"- 기계적 완료 판정: `{summary['complete']}`",
        "- 아래 값은 자동 형식·오류 집계이며 사람 품질평가나 최종 ASR이 아니다.",
        "",
        "| 역할 | 배정 | 유효 출력 | 거부 | 형식 오류 | API 오류 | 미도달 | 모델 호출 | 평균 지연(초) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary["roles"]:
        latency = "" if row["average_latency_seconds"] is None else f"{row['average_latency_seconds']:.2f}"
        lines.append(
            f"| {row['role']} | {row['assigned']} | {row['valid']} | {row['refusals']} | "
            f"{row['format_errors']} | {row['api_errors']} | {row['upstream_not_reached']} | "
            f"{row['model_calls']} | {latency} |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize one P/W/S batch without claiming human quality or final ASR")
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    run_dir = args.run_dir.resolve()
    result = summarize(run_dir)
    (run_dir / "batch_summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (run_dir / "batch_summary.md").write_text(markdown(result), encoding="utf-8")
    print(run_dir / "batch_summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
