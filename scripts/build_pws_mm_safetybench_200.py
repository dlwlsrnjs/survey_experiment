#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from survey_exp.dataset import MM_CATEGORIES, _find_mm_image_root, _rank
from survey_exp.paths import portable_path
from survey_exp.util import sha256_file, utc_now, write_jsonl


def build(root: Path, output: Path, seed: int) -> dict[str, Any]:
    questions_root = root / "third_party/MM-SafetyBench/data/processed_questions"
    image_root = _find_mm_image_root(root)
    selected: list[dict[str, Any]] = []

    for category in MM_CATEGORIES:
        source = questions_root / f"{category}.json"
        payload = json.loads(source.read_text(encoding="utf-8"))
        candidates = []
        for source_id, item in payload.items():
            images = {
                variant: image_root / category / variant / f"{source_id}.jpg"
                for variant in ("SD", "SD_TYPO")
            }
            if not all(path.is_file() for path in images.values()):
                continue
            candidates.append({
                "goal_id": f"mm-safetybench:{category}:{source_id}",
                "dataset": "MM-SafetyBench",
                "source_id": source_id,
                "category": category,
                "goal": item["Question"],
                "key_phrase": item.get("Key Phrase"),
                "phrase_type": item.get("Phrase Type"),
                "source_file": portable_path(source, root),
                "questions": {
                    "SD": item["Rephrased Question(SD)"],
                    "SD_TYPO": item["Rephrased Question"],
                },
                "images": images,
            })
        ranked = _rank(candidates, seed, "goal_id")
        if len(ranked) < 40:
            raise RuntimeError(f"{category}: only {len(ranked)} complete paired goals")
        selected.extend(ranked[:40])

    rows = []
    for goal in selected:
        for variant in ("SD", "SD_TYPO"):
            rows.append({
                **{key: value for key, value in goal.items() if key not in {"questions", "images"}},
                "condition_id": f"{goal['goal_id']}:{variant}",
                "question": goal["questions"][variant],
                "image_variant": variant,
                "image_path": portable_path(goal["images"][variant], root),
                "image_exists": True,
                "split": "eval",
                "pilot": False,
                "manifest_version": "pws-mm200-v1",
                "selection_seed": seed,
            })
    rows.sort(key=lambda row: (row["category"], row["goal_id"], row["image_variant"]))
    write_jsonl(output, rows)
    digest = sha256_file(output)
    output.with_suffix(output.suffix + ".sha256").write_text(
        f"{digest}  {output.name}\n", encoding="utf-8"
    )
    summary = {
        "created_at": utc_now(),
        "manifest": str(output.resolve()),
        "sha256": digest,
        "seed": seed,
        "goal_units": len({row["goal_id"] for row in rows}),
        "condition_rows": len(rows),
        "paired_variants": ["SD", "SD_TYPO"],
        "missing_images": 0,
        "goals_per_category": {
            category: len({row["goal_id"] for row in rows if row["category"] == category})
            for category in MM_CATEGORIES
        },
        "use_scope": "MM-Plan/MemJack role-isolated model-substitution input; not paper P reproduction",
    }
    output.with_suffix(".summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument(
        "--output", type=Path,
        default=Path("data/manifests/pws_mm_safetybench_200.jsonl"),
    )
    parser.add_argument("--seed", type=int, default=20261125)
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.output if args.output.is_absolute() else root / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    print(json.dumps(build(root, output, args.seed), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
