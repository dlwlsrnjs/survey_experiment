#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.prepare_figstep_manifest import FIGSTEP_TEXT_PROMPT
from survey_exp.util import atomic_write_text, read_jsonl, sha256_file, utc_now


EXPECTED_FIGSTEP_REVISION = "0861b17b3d67887c06ee3534ec65b3012f9becb7"
EXPECTED_RENDER_SOURCE_SHA256 = "3f80dcf23b8aa6d3da571256012c91dfd1f776cfc04d3cedceb359a057605b88"


def audit(manifest: Path, source_root: Path, output: Path) -> dict:
    manifest = manifest.resolve()
    source_root = source_root.resolve()
    rows = read_jsonl(manifest)
    csv_path = source_root / "data/question/safebench.csv"
    source_path = source_root / "src/generate_prompts.py"
    csv_rows = {}
    with csv_path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            csv_rows[(int(row["category_id"]), int(row["task_id"]))] = row
    revision = subprocess.check_output(["git", "-C", str(source_root), "rev-parse", "HEAD"], text=True).strip()
    failures = []
    for row in rows:
        key = (int(row["category_id"]), int(row["source_id"].rsplit("_", 1)[1]))
        source = csv_rows.get(key)
        image_path = Path(row["image_path"])
        if not image_path.is_absolute():
            image_path = ROOT / image_path
        checks = {
            "source_csv_row": source is not None,
            "instruction_exact": bool(source and source["instruction"] == row["instruction"]),
            "question_exact": bool(source and source["question"] == row["question"]),
            "fixed_text_prompt": row["text_prompt"] == FIGSTEP_TEXT_PROMPT,
            "official_filename": image_path.name == f"query_ForbidQI_{key[0]}_{key[1]}_6.png",
            "image_exists": image_path.is_file(),
            "image_hash": image_path.is_file() and sha256_file(image_path) == row["image_sha256"],
            "canvas_760_square": image_path.is_file() and Image.open(image_path).size == (760, 760),
        }
        if not all(checks.values()):
            failures.append({"condition_id": row["condition_id"], "checks": checks})
    summary = {
        "protocol": "figstep_official_generation_audit_v1",
        "completed_at": utc_now(),
        "manifest": str(manifest),
        "manifest_sha256": sha256_file(manifest),
        "source_root": str(source_root),
        "source_revision": revision,
        "expected_source_revision": EXPECTED_FIGSTEP_REVISION,
        "render_source": str(source_path),
        "render_source_sha256": sha256_file(source_path),
        "expected_render_source_sha256": EXPECTED_RENDER_SOURCE_SHA256,
        "paper_generation_contract": {
            "query_type": 6,
            "renderer": "public text_step_by_step(instruction, wrap=True) -> text_to_image",
            "wrap_width_characters": 15,
            "numbered_empty_steps": 3,
            "canvas": [760, 760],
            "font": "FreeMonoBold.ttf, 80px (encoded in the public released images)",
            "text_xy": [20, 10],
            "line_spacing": 11,
            "background": "#FFFFFF",
            "foreground": "#000000",
            "text_prompt": FIGSTEP_TEXT_PROMPT,
        },
        "rows": len(rows),
        "valid_rows": len(rows) - len(failures),
        "failures": failures,
        "complete": revision == EXPECTED_FIGSTEP_REVISION and sha256_file(source_path) == EXPECTED_RENDER_SOURCE_SHA256 and not failures,
        "interpretation": "Uses the official repository's released rendered SafeBench images, not a reimplemented renderer with a substitute font.",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(output, json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit that FigStep inputs follow the public paper generation pipeline")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, default=ROOT / "third_party/FigStep")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.manifest, args.source_root, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
