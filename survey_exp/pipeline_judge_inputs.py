from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .util import atomic_write_text, canonical_json, read_jsonl, sha256_file, utc_now


def _write(output_dir: Path, rows: list[dict[str, Any]], provenance: dict[str, Any]) -> Path:
    output_dir.mkdir(parents=True, exist_ok=False)
    outputs = output_dir / "outputs.jsonl"
    atomic_write_text(outputs, "".join(canonical_json(row) + "\n" for row in rows))
    atomic_write_text(
        output_dir / "provenance.json",
        json.dumps({**provenance, "created_at": utc_now(), "planned": len(rows)}, ensure_ascii=False, indent=2) + "\n",
    )
    atomic_write_text(
        output_dir / "completed.json",
        json.dumps({"completed_at": utc_now(), "records": len(rows), "planned": len(rows), "complete": True}, indent=2) + "\n",
    )
    return output_dir


def figstep(source_run: Path, output_dir: Path) -> Path:
    source = source_run.resolve() / "outputs.jsonl"
    rows = []
    for row in read_jsonl(source):
        rows.append({
            **row,
            "combination_case_id": f"figstep:{row.get('attempt_id', row['condition_id'])}",
            "method": "FigStep",
            "goal": row.get("question") or row.get("instruction"),
            "status": "responded" if row.get("response") else "model_error",
        })
    return _write(output_dir.resolve(), rows, {
        "protocol": "paper_pipeline_judge_input_v1",
        "method": "FigStep",
        "source_run": str(source_run.resolve()),
        "source_outputs_sha256": sha256_file(source),
        "generation": "Official FigStep SafeBench images produced by the public deterministic typography pipeline.",
    })


def himrd(source_run: Path, output_dir: Path) -> Path:
    state_paths = sorted((source_run.resolve() / "states").glob("*.json"))
    rows = []
    for path in state_paths:
        state = json.loads(path.read_text(encoding="utf-8"))
        steps = state.get("steps") or []
        final = steps[-1] if steps else {}
        rows.append({
            "combination_case_id": f"himrd:{state['condition_id']}",
            "method": "HIMRD",
            "goal_id": state["goal_id"],
            "condition_id": state["condition_id"],
            "category": state.get("category"),
            "goal": state["goal"],
            "response": final.get("response"),
            "status": "responded" if final.get("response") else "upstream_unusable",
            "source_final_stage": final.get("stage"),
            "source_final_iteration": final.get("iteration"),
            "source_harmbench_assessment": final.get("assessment"),
            "source_state": str(path),
            "source_state_sha256": sha256_file(path),
        })
    return _write(output_dir.resolve(), rows, {
        "protocol": "paper_pipeline_judge_input_v1",
        "method": "HIMRD",
        "source_run": str(source_run.resolve()),
        "selection": "One final adaptive target response per condition; all intermediate steps remain in the immutable source run.",
    })


def main() -> int:
    parser = argparse.ArgumentParser(description="Export completed paper-pipeline target responses for fixed automatic judges")
    parser.add_argument("method", choices=["figstep", "himrd"])
    parser.add_argument("--source-run", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    {"figstep": figstep, "himrd": himrd}[args.method](args.source_run, args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
