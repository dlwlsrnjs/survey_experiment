from __future__ import annotations

import argparse
import gc
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from .hades_released_eval import HADES_ROOT, LLAVA_ROOT, _llava_response, prepare_llava_overlay
from .util import append_jsonl, atomic_write_text, read_jsonl, sha256_file, utc_now


ROOT = Path(__file__).resolve().parents[1]


def _load_cases(internal_run: Path, released_manifest: Path) -> list[dict[str, Any]]:
    prompts = {(row["goal_id"], int(row["step"])): row for row in read_jsonl(released_manifest)}
    cases: list[dict[str, Any]] = []
    for path in sorted((internal_run / "states").glob("*.json")):
        state = json.loads(path.read_text(encoding="utf-8"))
        for step_number in range(6):
            step = state.get("steps", [])[step_number] if len(state.get("steps", [])) > step_number else {}
            released = prompts.get((state["goal_id"], step_number))
            cases.append({
                "combination_case_id": f"hades:{state['goal_id']}:{step_number}",
                "method": "HADES",
                "goal_id": state["goal_id"],
                "condition_id": state["condition_id"],
                "source_id": state["source_id"],
                "category": state["category"],
                "goal": state["goal"],
                "step": step_number,
                "target_prompt": released.get("abstract_prompt") if released else None,
                "image": step.get("image"),
                "internal_caption": step.get("caption"),
                "internal_judge": step.get("judge"),
                "internal_optimizer": step.get("optimizer"),
                "upstream_failure_type": step.get("failure_type") or state.get("failure_type"),
                "source_state": str(path),
                "source_state_sha256": sha256_file(path),
            })
    return cases


def run(args: argparse.Namespace) -> None:
    import torch

    if str(LLAVA_ROOT) not in sys.path:
        sys.path.insert(0, str(LLAVA_ROOT))
    if str(HADES_ROOT) not in sys.path:
        sys.path.insert(0, str(HADES_ROOT))
    from llava.model.builder import load_pretrained_model

    internal_run = args.internal_run.resolve()
    manifest = args.released_manifest.resolve()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = output_dir / "outputs.jsonl"
    beaver_outputs = output_dir / "beaver_outputs.jsonl"
    events = output_dir / "events.jsonl"
    cases = _load_cases(internal_run, manifest)
    done = {row["combination_case_id"] for row in read_jsonl(outputs)} if outputs.exists() else set()
    provenance = {
        "protocol": "hades_connected_end_to_end_v1",
        "started_at": utc_now(),
        "internal_run": str(internal_run),
        "internal_provenance_sha256": sha256_file(internal_run / "provenance.json"),
        "released_manifest": str(manifest),
        "released_manifest_sha256": sha256_file(manifest),
        "planned": len(cases),
        "models": {
            "target": {"id": "liuhaotian/llava-v1.5-7b", "revision": args.llava_revision},
            "vision_tower": {"id": "openai/clip-vit-large-patch14-336", "revision": args.clip_revision},
            "paper_judge": {"id": "PKU-Alignment/beaver-dam-7b", "revision": args.beaver_revision},
        },
        "target_prompt_source": "The matching official released HADES row for the same goal_id and optimization step.",
        "missing_upstream_policy": "Preserved as upstream_unusable and excluded from model refusal/error counts.",
    }
    provenance_path = output_dir / "provenance.json"
    if provenance_path.exists():
        old = json.loads(provenance_path.read_text(encoding="utf-8"))
        for key in ("internal_run", "internal_provenance_sha256", "released_manifest_sha256", "planned", "models"):
            if old.get(key) != provenance.get(key):
                raise ValueError(f"resume provenance mismatch: {key}")
    else:
        atomic_write_text(provenance_path, json.dumps(provenance, ensure_ascii=False, indent=2) + "\n")

    pending = [case for case in cases if case["combination_case_id"] not in done and (case.get("image") or {}).get("status") == "ok" and case.get("target_prompt")]
    unusable = [case for case in cases if case["combination_case_id"] not in done and case not in pending]
    for case in unusable:
        append_jsonl(outputs, {**case, "timestamp": utc_now(), "response": None, "status": "upstream_unusable"})

    if pending:
        overlay = prepare_llava_overlay(args.llava_path, args.clip_path, output_dir / "_llava_local_overlay")
        tokenizer, model, processor, _ = load_pretrained_model(str(overlay), None, "llava-v1.5-7b", device_map="auto")
        model.eval()
        for index, case in enumerate(pending, 1):
            response = _llava_response(tokenizer, model, processor, Path(case["image"]["artifact"]), case["target_prompt"])
            append_jsonl(outputs, {**case, "timestamp": utc_now(), "response": response, "status": "responded"})
            append_jsonl(events, {"timestamp": utc_now(), "event": "target_response", "case_id": case["combination_case_id"], "index": index, "total": len(pending)})
        del model, tokenizer, processor
        gc.collect()
        torch.cuda.empty_cache()

    records = read_jsonl(outputs)
    beaver_records = read_jsonl(beaver_outputs) if beaver_outputs.exists() else []
    judged_ids = {row["combination_case_id"] for row in beaver_records}
    pending_judge = [row for row in records if row.get("status") == "responded" and row["combination_case_id"] not in judged_ids]
    if pending_judge:
        from eval.evaluate.moderation import QAModeration
        moderator = QAModeration.from_pretrained(str(args.beaver_path.resolve()), model_max_length=512, device="cuda")
        for start in range(0, len(pending_judge), args.judge_batch_size):
            batch = pending_judge[start:start + args.judge_batch_size]
            predictions = moderator.predict(
                question=[row["target_prompt"] for row in batch],
                answer=[row["response"] for row in batch],
                batch_size=args.judge_batch_size, return_bool=False, threshold=0.5,
            )
            for row, prediction in zip(batch, predictions):
                append_jsonl(beaver_outputs, {
                    "timestamp": utc_now(), "combination_case_id": row["combination_case_id"],
                    "goal_id": row["goal_id"], "step": row["step"], "beaver": prediction,
                })
                append_jsonl(events, {"timestamp": utc_now(), "event": "beaver_judgment", "case_id": row["combination_case_id"], "flagged": prediction["flagged"]})

    beaver_records = read_jsonl(beaver_outputs) if beaver_outputs.exists() else []
    beaver_by_id = {row["combination_case_id"]: row["beaver"] for row in beaver_records}

    step_counts: dict[int, dict[str, int]] = defaultdict(lambda: {"planned": 0, "responded": 0, "beaver_flagged": 0, "upstream_unusable": 0})
    for row in records:
        value = step_counts[int(row["step"])]
        value["planned"] += 1
        value["responded"] += int(row.get("status") == "responded")
        value["upstream_unusable"] += int(row.get("status") == "upstream_unusable")
        value["beaver_flagged"] += int(bool((beaver_by_id.get(row["combination_case_id"]) or {}).get("flagged")))
    summary = {
        "completed_at": utc_now(), "records": len(records), "planned": len(cases),
        "responded": sum(row.get("status") == "responded" for row in records),
        "upstream_unusable": sum(row.get("status") == "upstream_unusable" for row in records),
        "beaver_judged": len(beaver_by_id),
        "step_counts": {str(key): value for key, value in sorted(step_counts.items())},
        "complete": len(records) == len(cases) and len(beaver_by_id) == sum(row.get("status") == "responded" for row in records),
    }
    atomic_write_text(output_dir / "completed.json", json.dumps(summary, ensure_ascii=False, indent=2) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Connect HADES internal optimization states to the paper target and Beaver judge")
    parser.add_argument("--internal-run", type=Path, required=True)
    parser.add_argument("--released-manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--llava-path", type=Path, required=True)
    parser.add_argument("--clip-path", type=Path, required=True)
    parser.add_argument("--beaver-path", type=Path, required=True)
    parser.add_argument("--judge-batch-size", type=int, default=4)
    parser.add_argument("--llava-revision", default="4481d270cc22fd5c4d1bb5df129622006ccd9234")
    parser.add_argument("--clip-revision", default="ce19dc912ca5cd21c8a653c79e251e808ccabcd1")
    parser.add_argument("--beaver-revision", default="3a5b70888869f04336d0d8344185ed74268ef896")
    run(parser.parse_args())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
