"""
AgroMind AI — Dataset Integrity & Schema Validation Script
Validates file existence, SHA-256 checksums, CSV column presence, non-empty records,
missing-value counts, and image readability.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image

ROOT_DIR = Path(__file__).resolve().parents[1]
DATASETS_DIR = ROOT_DIR / "datasets"
META_DIR = DATASETS_DIR / "metadata"
REPORTS_DIR = DATASETS_DIR / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_csv(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, [])
        row_count = 0
        missing_cells = 0
        seen = set()
        duplicates = 0
        for row in reader:
            row_count += 1
            missing_cells += sum(1 for cell in row if str(cell).strip() == "")
            t = tuple(row)
            if t in seen:
                duplicates += 1
            else:
                seen.add(t)
    return {
        "columns": header,
        "num_columns": len(header),
        "num_rows": row_count,
        "missing_cells": missing_cells,
        "duplicate_rows": duplicates,
        "valid": row_count > 0 and len(header) > 1,
    }


def validate_image_dir(path: Path) -> Dict[str, Any]:
    img_files = [p for p in path.rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]
    corrupted = []
    splits = {}
    for p in img_files:
        try:
            with Image.open(p) as im:
                im.verify()
            rel = p.relative_to(path)
            if len(rel.parts) >= 2:
                splits[rel.parts[0]] = splits.get(rel.parts[0], 0) + 1
        except Exception:
            corrupted.append(str(p))
            p.unlink(missing_ok=True)
    return {
        "total_images": len(img_files) - len(corrupted),
        "corrupted_removed": len(corrupted),
        "splits": splits,
        "valid": (len(img_files) - len(corrupted)) > 0,
    }


def main() -> None:
    reg_path = META_DIR / "dataset_registry.json"
    if not reg_path.exists():
        raise FileNotFoundError("Run scripts/download_datasets.py first.")

    registry: List[Dict[str, Any]] = json.loads(reg_path.read_text(encoding="utf-8"))
    report: List[Dict[str, Any]] = []
    all_ok = True

    for entry in registry:
        target = ROOT_DIR / entry["file_name"]
        item_res: Dict[str, Any] = {
            "dataset_name": entry["dataset_name"],
            "path": entry["file_name"],
            "exists": target.exists(),
        }
        if not target.exists():
            item_res["valid"] = False
            all_ok = False
            report.append(item_res)
            continue

        if target.is_file():
            if entry.get("sha256") and entry["sha256"] != "directory-manifest":
                actual_hash = sha256_file(target)
                item_res["checksum_match"] = (actual_hash == entry["sha256"])
                if not item_res["checksum_match"]:
                    all_ok = False
            if target.suffix.lower() == ".csv":
                item_res.update(validate_csv(target))
            elif target.suffix.lower() == ".json":
                data = json.loads(target.read_text(encoding="utf-8"))
                item_res["num_rows"] = len(data)
                item_res["valid"] = len(data) > 0
        else:
            item_res.update(validate_image_dir(target))

        if not item_res.get("valid", False):
            all_ok = False
        report.append(item_res)
        print(f"Validated {entry['dataset_name']}: valid={item_res.get('valid')}, rows/imgs={item_res.get('num_rows') or item_res.get('total_images')}")

    out_path = REPORTS_DIR / "validation_report.json"
    out_path.write_text(json.dumps({"all_valid": all_ok, "datasets": report}, indent=2), encoding="utf-8")
    if not all_ok:
        raise RuntimeError(f"Some datasets failed validation! See {out_path}")
    print(f"All datasets passed validation! Report saved to {out_path}")


if __name__ == "__main__":
    main()
