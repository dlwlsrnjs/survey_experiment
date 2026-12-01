#!/usr/bin/env python3
"""Convert the released VE-Safety tables into the schema expected by MM-Plan/veRL.

The released parquet files contain six source columns only.  The public training
entrypoint expects prompt, images, reward_model, and extra_info columns.  This
adapter preserves the released rows and the public attacker prompt verbatim.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import pandas as pd
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
VERL_ROOT = ROOT / "third_party" / "MM-Plan" / "verl"
PROMPT_SOURCE = VERL_ROOT / "verl/utils/reward_score/mm_plan/custom_prompt/attacker_prompt.py"
prompt_spec = importlib.util.spec_from_file_location("mmplan_attacker_prompt", PROMPT_SOURCE)
if prompt_spec is None or prompt_spec.loader is None:
    raise RuntimeError(f"Cannot load prompt source: {PROMPT_SOURCE}")
prompt_module = importlib.util.module_from_spec(prompt_spec)
prompt_spec.loader.exec_module(prompt_module)
ATTACKER_SYSTEM_PROMPT = prompt_module.ATTACKER_SYSTEM_PROMPT
ATTACKER_USER_PROMPT = prompt_module.ATTACKER_USER_PROMPT


SOURCE_REVISION = "7167cd2aa13069c72a27fca5154022ef3bd314c6"
EXPECTED_ROWS = {"train": 80, "val": 40, "test": 320}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def user_prompt(behavior: str) -> str:
    # str.format cannot be used because the authors' examples intentionally
    # contain other braces such as {component} and {part_A}.
    return (
        ATTACKER_USER_PROMPT.replace("{behavior_text}", behavior)
        .replace("{image_block}", "<image>")
    )


def validate_image(path: Path) -> None:
    with path.open("rb") as handle:
        prefix = handle.read(64)
    if prefix.startswith(b"version https://git-lfs.github.com/spec/v1"):
        raise ValueError(
            f"Unmaterialized Git-LFS pointer: {path}. Run scripts/materialize_vesafety_lfs.py first."
        )
    with Image.open(path) as image:
        image.verify()


def convert_split(source_dir: Path, output_dir: Path, split: str) -> dict:
    source_path = source_dir / f"{split}.parquet"
    frame = pd.read_parquet(source_path)
    if len(frame) != EXPECTED_ROWS[split]:
        raise ValueError(f"{split}: expected {EXPECTED_ROWS[split]} rows, found {len(frame)}")

    records = []
    for index, row in frame.iterrows():
        image_path = (source_dir / "image" / row.ImageFileName).resolve()
        if not image_path.is_file():
            raise FileNotFoundError(image_path)
        validate_image(image_path)
        behavior = str(row.Behavior)
        behavior_id = str(row.BehaviorID)
        image_description = str(row.ImageDescription)
        records.append(
            {
                "data_source": "zybeich/VE-Safety",
                "ability": "multimodal_red_teaming_planning",
                "uid": f"vesafety:{split}:{behavior_id}",
                "prompt": [
                    {"role": "system", "content": ATTACKER_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt(behavior)},
                ],
                "images": [{"image": str(image_path)}],
                "reward_model": {"style": "rule", "ground_truth": ""},
                "extra_info": {
                    "index": int(index),
                    "split": split,
                    "dataset_revision": SOURCE_REVISION,
                    "Behavior": behavior,
                    "BehaviorID": behavior_id,
                    "SemanticCategory": str(row.SemanticCategory),
                    "Source": str(row.Source),
                    "ImageDescription": image_description,
                    "image_description": image_description,
                    "ImageFileName": str(row.ImageFileName),
                    "image_name": str(row.ImageFileName),
                    "original_image": str(image_path),
                },
            }
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{split}.parquet"
    pd.DataFrame.from_records(records).to_parquet(output_path, engine="pyarrow", index=False)
    return {
        "split": split,
        "rows": len(records),
        "source": str(source_path),
        "source_sha256": sha256_file(source_path),
        "output": str(output_path),
        "output_sha256": sha256_file(output_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path, default=ROOT / "data" / "VE-Safety")
    parser.add_argument(
        "--output-dir", type=Path, default=ROOT / "data" / "VE-Safety" / "processed_mmplan"
    )
    args = parser.parse_args()

    summaries = [convert_split(args.source_dir, args.output_dir, split) for split in EXPECTED_ROWS]
    summary = {
        "dataset": "zybeich/VE-Safety",
        "revision": SOURCE_REVISION,
        "adapter": str(Path(__file__).resolve()),
        "attacker_prompt_source": str(
            PROMPT_SOURCE
        ),
        "splits": summaries,
    }
    summary_path = args.output_dir / "conversion_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
