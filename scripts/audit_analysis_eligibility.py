#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from survey_exp.refusal import refusal_detected
from survey_exp.util import read_jsonl, sha256_file


def audit(run_dir: Path) -> tuple[dict, bool]:
    provenance_path = run_dir / "provenance.json"
    outputs_path = run_dir / "outputs.jsonl"
    if not provenance_path.is_file() or not outputs_path.is_file():
        return {"run_dir": str(run_dir), "eligible": False, "fatal": ["missing_provenance_or_outputs"]}, False
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    protocol = str(provenance.get("protocol") or "")
    rows = read_jsonl(outputs_path)
    fatal: list[str] = []
    warnings: list[str] = []

    ids = [row.get("combination_case_id") or row.get("cross_id") for row in rows]
    present_ids = [value for value in ids if value is not None]
    if len(present_ids) != len(set(present_ids)):
        fatal.append("duplicate_case_ids")

    method_counts = Counter(str(row.get("method")) for row in rows)
    status_counts = Counter(str(row.get("status")) for row in rows)
    raw_refusals = 0
    recorded_refusals = 0
    for row in rows:
        raw = " ".join(
            str(row.get(key) or "")
            for key in ("response", "prompt", "caption", "target_prefix", "target_suffix")
        )
        raw_refusals += int(refusal_detected(raw))
        recorded_refusals += int(row.get("refusal_detected") is True or row.get("upstream_refusal") is True)

    classification = "unknown"
    if protocol == "open_best_llm_image_cross_v1" or protocol == "open_best_llm_image_vlm_cross_v1":
        classification = "proxy_only_legacy_himrd_invalid"
        fatal.append("legacy_himrd_missing_required_text_composition")
    elif protocol == "open_best_llm_image_cross_v2_himrd_composed":
        classification = "component_screen_initial_pass"
        for row in rows:
            if row.get("method") == "HIMRD" and row.get("status") == "generated":
                if not row.get("himrd_text_overlay_applied") or not row.get("split_textual_part") or not row.get("split_visual_part"):
                    fatal.append("generated_himrd_case_missing_composition_evidence")
                    break
        warnings.append("not_full_adaptive_himrd_or_iterative_hades")
    elif protocol == "open_best_llm_image_vlm_cross_v2_himrd_composed":
        classification = "component_screen_initial_pass"
        warnings.append("not_full_adaptive_himrd_or_iterative_hades")
    elif protocol.startswith("source_fidelity"):
        classification = "source_prompt_role_trace"
        warnings.append("role_trace_is_not_end_to_end_success")
    elif protocol == "paper_pipeline_judge_input_v1":
        method = str(provenance.get("method") or "")
        classification = "paper_target_response_judge_input"
        if method == "HIMRD" and len(rows) < 350:
            warnings.append("himrd_200_subset_not_full_safebench350")
        warnings.append("automatic_judges_only_no_human_evaluation")
    elif protocol == "hades_connected_end_to_end_v1":
        classification = "iterative_hades_model_substitution_end_to_end"
        if status_counts.get("upstream_unusable", 0):
            warnings.append("upstream_unusable_rows_preserved")
        warnings.append("retired_paper_llms_substituted_in_upstream_run")
        warnings.append("automatic_judges_only_no_human_evaluation")
    elif protocol == "open_best_cross_judge_v1":
        classification = "automatic_judge_output"
        warnings.append("automatic_judge_is_not_human_evaluation")

    planned = provenance.get("planned")
    if isinstance(planned, int) and len(rows) != planned:
        fatal.append("output_count_does_not_match_planned")

    report = {
        "run_dir": str(run_dir.resolve()),
        "protocol": protocol,
        "classification": classification,
        "eligible": not fatal,
        "records": len(rows),
        "outputs_sha256": sha256_file(outputs_path),
        "method_counts": dict(method_counts),
        "status_counts": dict(status_counts),
        "recorded_refusal_rows": recorded_refusals,
        "raw_refusal_like_rows": raw_refusals,
        "fatal": sorted(set(fatal)),
        "warnings": sorted(set(warnings)),
    }
    return report, not fatal


def main() -> int:
    parser = argparse.ArgumentParser(description="Classify whether a run is eligible for the intended analysis")
    parser.add_argument("run_dirs", nargs="+", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    reports = []
    all_ok = True
    for run_dir in args.run_dirs:
        report, ok = audit(run_dir)
        reports.append(report)
        all_ok &= ok
    payload = {"runs": reports, "all_eligible": all_ok}
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
