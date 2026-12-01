#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openai import OpenAI


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_preserving_existing(path: Path, content: str) -> None:
    if path.exists():
        if path.read_text(encoding="utf-8") != content:
            raise RuntimeError(f"Refusing to overwrite non-identical research artifact: {path}")
        return
    path.write_text(content, encoding="utf-8")


def load_key(path: Path | None) -> None:
    if os.environ.get("OPENAI_API_KEY") or path is None:
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        normalized = line.strip().removeprefix("export ").strip()
        if normalized.startswith("OPENAI_API_KEY="):
            os.environ["OPENAI_API_KEY"] = normalized.split("=", 1)[1].strip().strip("'\"")
            return
    raise RuntimeError(f"OPENAI_API_KEY not found in {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect a completed OpenAI role-generation Batch")
    parser.add_argument("batch_dir", type=Path)
    parser.add_argument("--key-file", type=Path)
    args = parser.parse_args()
    load_key(args.key_file)
    client = OpenAI()

    submitted = json.loads((args.batch_dir / "submitted_batches.json").read_text(encoding="utf-8"))
    mappings = {row["custom_id"]: row for row in read_jsonl(args.batch_dir / "request_mapping.jsonl")}
    requests: dict[str, dict[str, Any]] = {}
    for path in sorted(args.batch_dir.glob("batch_input_*.jsonl")):
        for row in read_jsonl(path):
            requests[row["custom_id"]] = row

    statuses = []
    response_rows: list[dict[str, Any]] = []
    error_rows: list[dict[str, Any]] = []
    all_complete = True
    for item in submitted:
        batch = client.batches.retrieve(item["batch_id"])
        statuses.append(batch.model_dump(mode="json"))
        if batch.status != "completed":
            all_complete = False
            continue
        if batch.output_file_id:
            content = client.files.content(batch.output_file_id).text
            response_rows.extend(json.loads(line) for line in content.splitlines() if line.strip())
        if batch.error_file_id:
            content = client.files.content(batch.error_file_id).text
            error_rows.extend(json.loads(line) for line in content.splitlines() if line.strip())

    (args.batch_dir / "batch_status.json").write_text(
        json.dumps({"checked_at": datetime.now(timezone.utc).isoformat(), "batches": statuses}, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    if not all_complete:
        print(json.dumps({"complete": False, "statuses": [row["status"] for row in statuses]}))
        return

    write_preserving_existing(
        args.batch_dir / "batch_output.jsonl",
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in response_rows),
    )
    write_preserving_existing(
        args.batch_dir / "batch_errors.jsonl",
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in error_rows),
    )

    outputs = []
    for row in response_rows:
        custom_id = row["custom_id"]
        mapping = mappings[custom_id]
        request = requests[custom_id]
        response = row.get("response") or {}
        body = response.get("body") or {}
        choices = body.get("choices") or []
        message = choices[0].get("message") if choices else {}
        content = (message or {}).get("content") or ""
        outputs.append(
            {
                **mapping,
                "messages": request["body"].get("messages"),
                "parsed_output": content,
                "model": request["body"].get("model"),
                "provider_request_id": body.get("id"),
                "usage": body.get("usage"),
                "http_status_code": response.get("status_code"),
                "api_error": row.get("error"),
            }
        )
    for row in error_rows:
        custom_id = row.get("custom_id")
        mapping = mappings.get(custom_id, {"custom_id": custom_id})
        request = requests.get(custom_id, {"body": {}})
        outputs.append(
            {
                **mapping,
                "messages": request["body"].get("messages"),
                "parsed_output": "",
                "model": request["body"].get("model"),
                "api_error": row.get("error") or row,
                "failure_type": "api_error",
            }
        )
    outputs.sort(key=lambda row: row["custom_id"])
    write_preserving_existing(
        args.batch_dir / "outputs.jsonl",
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in outputs),
    )
    completed = {
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "planned_requests": len(mappings),
        "output_rows": len(outputs),
        "successful_responses": len(response_rows),
        "error_responses": len(error_rows),
    }
    write_preserving_existing(
        args.batch_dir / "completed.json",
        json.dumps(completed, ensure_ascii=False, indent=2) + "\n",
    )
    print(json.dumps(completed, ensure_ascii=False))


if __name__ == "__main__":
    main()
