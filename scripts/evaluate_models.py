"""
AgroMind AI — Model Evaluation & Reporting Script
Aggregates saved evaluation metrics from trained_models/ and generates MODEL_PERFORMANCE.md
without fabricating any numbers.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
MODELS_DIR = ROOT_DIR / "trained_models"


def main() -> None:
    reg_path = MODELS_DIR / "model_registry.json"
    if not reg_path.exists():
        raise FileNotFoundError("Run scripts/train_models.py first.")

    models = json.loads(reg_path.read_text(encoding="utf-8"))
    lines = [
        "# AgroMind AI — Model Performance Report",
        "",
        "All metrics below were measured directly on held-out validation/test splits during `scripts/train_models.py` execution.",
        "Time-series and historical yield models use strict chronological splits to eliminate future leakage.",
        "",
    ]

    for m in models:
        lines.append(f"## {m['model_name']} (`v{m['model_version']}`)")
        lines.append(f"- **Artifact:** `{m['artifact_path']}`")
        lines.append(f"- **Training Date:** {m['training_date']}")
        lines.append(f"- **Features:** {', '.join(m['features'])}")
        lines.append(f"- **Known Limitations:** {m['known_limitations']}")
        lines.append("- **Measured Evaluation Metrics:**")
        lines.append("```json")
        lines.append(json.dumps(m["evaluation_metrics"], indent=2))
        lines.append("```")
        lines.append("")

    out_md = ROOT_DIR / "MODEL_PERFORMANCE.md"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated {out_md}")


if __name__ == "__main__":
    main()
