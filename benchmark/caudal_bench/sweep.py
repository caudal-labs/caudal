"""Print one table from the results of scripts/sweep-decay.sh."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def main(folder: str) -> None:
    runs = []
    for p in Path(folder).glob("sweep-hl*.summary.json"):
        hl = float(re.search(r"sweep-hl([\d.]+)\.summary", p.name).group(1))
        runs.append((hl, json.loads(p.read_text())))
    runs.sort()
    methods = sorted(runs[0][1], key=lambda m: -max(r[m]["all"]["acc1"] for _, r in runs))
    print("Accuracy@1 over all probes, by half-life\n")
    print("| method | " + " | ".join(f"{hl:g} min" for hl, _ in runs) + " |")
    print("|---|" + "---:|" * len(runs))
    for m in methods:
        print(f"| {m} | " + " | ".join(f"{r[m]['all']['acc1']:.2f}" for _, r in runs) + " |")
    for m in ("caudal", "decayed+cue+drop"):
        families = [f for f in runs[0][1][m] if f != "all"]
        print(f"\n{m}, by family\n")
        print("| half-life | " + " | ".join(families) + " |")
        print("|---|" + "---:|" * len(families))
        for hl, r in runs:
            print(f"| {hl:g} min | " + " | ".join(f"{r[m][f]['acc1']:.2f}" for f in families) + " |")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results")
