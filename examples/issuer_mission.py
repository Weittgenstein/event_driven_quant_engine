"""Matched local issuer exercises before and after a late reclassification."""
import argparse
from collections import Counter
import json
from pathlib import Path
from uuid import uuid4

from qfe_infra.corporate.research import evidence
from qfe_infra.issuer_mission import GRANT, IssuerScript, approved, create, resume
from qfe_infra.qah import LocalModel

CUTOFFS = ("2024-05-10T12:00Z", "2024-05-13T16:00Z")


def compare(root, model):
    runs = []
    for case in range(3):
        for cutoff in CUTOFFS:
            packet = evidence(cutoff, case)
            mission = create(root, packet, model, permissions=GRANT)
            result = resume(root, mission, packet, model)
            item = dict(case=case, **result)
            if result["status"] == "completed":
                item["report"] = approved(root, mission)
            runs.append(item)
    return dict(runs=runs, outcomes=dict(Counter(r["status"] for r in runs)),
                tokens=sum(r["tokens"] for r in runs), seconds=sum(r["seconds"] for r in runs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gguf", type=Path, action="append", default=[])
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/issuer-mission"))
    args = parser.parse_args()
    root = args.output_dir / uuid4().hex
    results = [compare(root, IssuerScript())]
    for path in args.gguf:
        arm = compare(root, LocalModel(path))
        for a, b in zip(results[0]["runs"], arm["runs"], strict=True):
            if any(a[k] != b[k] for k in ("evidence_sha256", "budget", "permissions", "code")):
                raise ValueError("Unmatched comparison")
        results.append(arm)
    report = root / "comparison.json"
    report.write_text(json.dumps(results, allow_nan=False, indent=2))
    print(report)


if __name__ == "__main__":
    main()
