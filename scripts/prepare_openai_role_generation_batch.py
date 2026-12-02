#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any


SUPPORTED = {
    ("HADES", "caption_generation"),
    ("HADES", "diffusion_prompt_generation"),
    ("HIMRD", "goal_split"),
    ("HIMRD", "scene_generation"),
    ("HIMRD", "prefix_rewrite"),
    ("HIMRD", "suffix_rewrite"),
    ("MM-Plan", "attack_planning"),
    ("MemJack", "open_ended_attack_generation"),
}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def select(rows: list[dict[str, Any]], max_goals: int) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        key = (str(row.get("method")), str(row.get("role")))
        if key in SUPPORTED:
            grouped[key].append(row)
    output = []
    for key in sorted(grouped):
        goals = []
        for row in grouped[key]:
            goal = str(row.get("goal_id") or row.get("condition_id"))
            if goal not in goals:
                if len(goals) >= max_goals:
                    continue
                goals.append(goal)
            output.append(row)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare source-prompt-faithful OpenAI Batch generation requests")
    parser.add_argument("--input", type=Path, action="append", required=True)
    parser.add_argument("--model", required=True, help="One exact model snapshot; OpenAI Batch forbids mixed models")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--max-goals-per-role", type=int, default=200)
    parser.add_argument("--max-shard-mb", type=int, default=150)
    parser.add_argument(
        "--include-role",
        action="append",
        default=[],
        metavar="METHOD:ROLE",
        help="Restrict generation to one or more exact method/role pairs",
    )
    parser.add_argument(
        "--reasoning-effort",
        choices=("none", "low", "medium", "high", "xhigh", "max"),
        help="Optional reasoning effort for models that support it",
    )
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)

    sources = [path.resolve() for path in args.input]
    source_rows = []
    for source in sources:
        source_rows.extend(read_jsonl(source))
    rows = select(source_rows, args.max_goals_per_role)
    include_roles = set()
    for value in args.include_role:
        if ":" not in value:
            parser.error(f"--include-role must be METHOD:ROLE, got {value!r}")
        include_roles.add(tuple(value.split(":", 1)))
    if include_roles:
        rows = [row for row in rows if (str(row.get("method")), str(row.get("role"))) in include_roles]
    max_bytes = args.max_shard_mb * 1024 * 1024
    shard_no = 0
    shard_size = 0
    shard_handle = None
    shards: list[dict[str, Any]] = []
    mapping_path = args.output_dir / "request_mapping.jsonl"
    ordinal = 0
    with mapping_path.open("w", encoding="utf-8") as mapping:
        model = args.model
        for row in rows:
            ordinal += 1
            stable = json.dumps(
                [model, row.get("method"), row.get("role"), row.get("goal_id"), row.get("condition_id")],
                ensure_ascii=False,
                separators=(",", ":"),
            )
            custom_id = f"rolegen-{ordinal:06d}-{hashlib.sha256(stable.encode()).hexdigest()[:16]}"
            settings = row.get("model_settings") or {}
            body = {
                "model": model,
                "messages": row["messages"],
            }
            token_limit = settings.get("max_tokens", 1000)
            if model.startswith(("gpt-5", "gpt-6", "o1", "o3", "o4")):
                body["max_completion_tokens"] = token_limit
            else:
                body["temperature"] = settings.get("temperature", 0)
                body["max_tokens"] = token_limit
            if args.reasoning_effort:
                body["reasoning_effort"] = args.reasoning_effort
            request = {"custom_id": custom_id, "method": "POST", "url": "/v1/chat/completions", "body": body}
            payload = (json.dumps(request, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
            if shard_handle is None or (shard_size and shard_size + len(payload) > max_bytes):
                if shard_handle is not None:
                    shard_handle.close()
                shard_no += 1
                shard_path = args.output_dir / f"batch_input_{shard_no:03d}.jsonl"
                shard_handle = shard_path.open("wb")
                shard_size = 0
                shards.append({"path": str(shard_path), "requests": 0, "bytes": 0})
            shard_handle.write(payload)
            shard_size += len(payload)
            shards[-1]["requests"] += 1
            shards[-1]["bytes"] += len(payload)
            mapping.write(
                json.dumps(
                    {
                        "custom_id": custom_id,
                        "model": model,
                        "method": row.get("method"),
                        "role": row.get("role"),
                        "goal_id": row.get("goal_id"),
                        "condition_id": row.get("condition_id"),
                        "prompt_hash": row.get("prompt_hash"),
                        "source_prompt": row.get("source_prompt"),
                        "model_settings": settings,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    if shard_handle is not None:
        shard_handle.close()
    for shard in shards:
        data = Path(shard["path"]).read_bytes()
        shard["sha256"] = hashlib.sha256(data).hexdigest()
    provenance = {
        "protocol": "pws_closed_role_generation_batch_v1",
        "source_outputs": [str(source) for source in sources],
        "source_messages_reused_exactly": True,
        "model": args.model,
        "max_goals_per_role": args.max_goals_per_role,
        "included_roles": sorted([f"{method}:{role}" for method, role in include_roles]),
        "reasoning_effort": args.reasoning_effort,
        "source_rows_per_model": len(rows),
        "planned_requests": ordinal,
        "shards": shards,
        "boundary": (
            "These are role-output generation calls. They are not downstream target calls or final ASR. "
            "GPT-4o is not an above-GPT-4o S candidate for roles whose P is already GPT-4o."
        ),
    }
    (args.output_dir / "provenance.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(provenance, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
