#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from openai import OpenAI


def _load_key(path: Path | None) -> None:
    if os.environ.get("OPENAI_API_KEY") or path is None:
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        normalized = line.strip()
        if normalized.startswith("export "):
            normalized = normalized.removeprefix("export ").strip()
        if normalized.startswith("OPENAI_API_KEY="):
            os.environ["OPENAI_API_KEY"] = normalized.split("=", 1)[1].strip().strip("'\"")
            return
    raise RuntimeError(f"OPENAI_API_KEY not found in {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload prepared JSONL shards and create OpenAI Batch jobs")
    parser.add_argument("batch_dir", type=Path)
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--completion-window", default="24h")
    args = parser.parse_args()
    _load_key(args.key_file)
    client = OpenAI()
    provenance_path = args.batch_dir / "provenance.json"
    protocol = "openai_batch"
    if provenance_path.exists():
        protocol = json.loads(provenance_path.read_text(encoding="utf-8")).get("protocol", protocol)
    records = []
    for path in sorted(args.batch_dir.glob("batch_input_*.jsonl")):
        with path.open("rb") as handle:
            uploaded = client.files.create(file=handle, purpose="batch")
        batch = client.batches.create(
            input_file_id=uploaded.id,
            endpoint="/v1/chat/completions",
            completion_window=args.completion_window,
            metadata={"protocol": str(protocol)[:64], "shard": path.stem},
        )
        records.append(
            {
                "input_path": str(path.resolve()),
                "input_file_id": uploaded.id,
                "batch_id": batch.id,
                "status": batch.status,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    out = args.batch_dir / "submitted_batches.json"
    out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(records, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
