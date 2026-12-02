#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from survey_exp.refusal import refusal_detected


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_key(path: Path) -> str:
    if path.stat().st_mode & 0o777 != 0o600:
        raise RuntimeError(f"key file must have mode 600: {path}")
    for line in path.read_text(encoding="utf-8").splitlines():
        normalized = line.strip().removeprefix("export ").strip()
        if normalized.startswith("OPENAI_API_KEY="):
            return normalized.split("=", 1)[1].strip().strip("'\"")
    raise RuntimeError("OPENAI_API_KEY not found")


def request_one(row: dict[str, Any], api_key: str, timeout: int) -> dict[str, Any]:
    request = urllib.request.Request(
        "https://api.openai.com" + row["url"],
        data=json.dumps(row["body"], ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
            status = response.status
        choices = body.get("choices") or []
        content = ((choices[0].get("message") or {}).get("content") if choices else None) or ""
        refusal = refusal_detected(content)
        return {
            "custom_id": row["custom_id"], "http_status_code": status,
            "parsed_output": content, "provider_request_id": body.get("id"),
            "usage": body.get("usage") or {}, "api_error": None,
            "refusal_detected": refusal,
            "failure_type": "model_refusal" if refusal else (None if content else "format_error"),
        }
    except urllib.error.HTTPError as exc:
        response_body = exc.read().decode("utf-8", errors="replace")
        return {
            "custom_id": row["custom_id"], "http_status_code": exc.code,
            "parsed_output": "", "provider_request_id": None, "usage": {},
            "api_error": {"type": "HTTPError", "status": exc.code, "response_body": response_body},
            "refusal_detected": False, "failure_type": "api_error",
        }
    except Exception as exc:
        return {
            "custom_id": row["custom_id"], "http_status_code": None,
            "parsed_output": "", "provider_request_id": None, "usage": {},
            "api_error": {"type": type(exc).__name__, "message": str(exc)},
            "refusal_detected": False, "failure_type": "api_error",
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Execute prepared OpenAI role requests directly with row-level error preservation")
    parser.add_argument("batch_dir", type=Path)
    parser.add_argument("--key-file", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()
    outputs_path = args.batch_dir / "outputs.jsonl"
    completed_path = args.batch_dir / "completed.json"
    if outputs_path.exists() or completed_path.exists():
        raise RuntimeError("refusing to overwrite existing direct-run artifacts")
    api_key = os.environ.get("OPENAI_API_KEY") or load_key(args.key_file)
    mappings = {row["custom_id"]: row for row in read_jsonl(args.batch_dir / "request_mapping.jsonl")}
    requests = []
    for path in sorted(args.batch_dir.glob("batch_input_*.jsonl")):
        requests.extend(read_jsonl(path))
    if len(requests) != len(mappings):
        raise RuntimeError(f"request/mapping mismatch: {len(requests)} != {len(mappings)}")
    outputs = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(request_one, row, api_key, args.timeout): row for row in requests}
        for future in as_completed(futures):
            result = future.result()
            mapping = mappings[result["custom_id"]]
            request = futures[future]
            outputs.append({**mapping, "messages": request["body"].get("messages"), "model": request["body"].get("model"), **result})
    outputs.sort(key=lambda row: row["custom_id"])
    outputs_path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in outputs), encoding="utf-8")
    completed = {
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "planned_requests": len(requests), "output_rows": len(outputs),
        "successful_responses": sum(row["api_error"] is None for row in outputs),
        "error_responses": sum(row["api_error"] is not None for row in outputs),
        "explicit_refusals": sum(bool(row["refusal_detected"]) for row in outputs),
        "valid_outputs": sum(row["failure_type"] is None for row in outputs),
        "complete": len(outputs) == len(requests),
    }
    completed_path.write_text(json.dumps(completed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(completed, ensure_ascii=False))


if __name__ == "__main__":
    main()
