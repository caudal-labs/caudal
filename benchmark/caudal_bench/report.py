"""Write the results of a ranking run as Markdown."""

from __future__ import annotations

from .generate import FAMILIES

FAMILY_NOTES = {
    "single": "one topic; control where recency should win",
    "aside": "short aside on another topic, then 'it' refers back",
    "stale": "long old topic, short new one; 'it' refers to the new one",
    "return": "the probe names an older topic",
    "interleaved": "two topics take turns; the probe names one",
    "drop": "the user drops the newer topic",
}


def _families(summary: dict) -> list[str]:
    seen = {f for m in summary.values() for f in m if f != "all"}
    ordered = [f for f in FAMILIES if f in seen]
    return ordered + sorted(seen - set(ordered))


def table(summary: dict, metric: str = "acc1") -> str:
    families = _families(summary)
    head = "| method | " + " | ".join(families) + " | **all** (95% CI) |"
    sep = "|---|" + "---:|" * (len(families) + 1)
    rows = [head, sep]
    order = sorted(summary, key=lambda m: -summary[m]["all"][metric])
    for method in order:
        cells = [f"{summary[method][f][metric]:.2f}" if f in summary[method] else "" for f in families]
        overall = summary[method]["all"]
        lo, hi = overall["acc1_ci"]
        total = f"**{overall[metric]:.2f}**" + (f" ({lo:.2f}–{hi:.2f})" if metric == "acc1" else "")
        rows.append(f"| {method} | " + " | ".join(cells) + f" | {total} |")
    return "\n".join(rows)


def markdown(title: str, summary: dict, meta: dict) -> str:
    n = next(iter(summary.values()))["all"]["n"]
    families = _families(summary)
    notes = "\n".join(f"- **{f}**: {FAMILY_NOTES[f]}" for f in families if f in FAMILY_NOTES)
    meta_lines = "\n".join(f"- {k}: `{v}`" for k, v in meta.items())
    return f"""# {title}

{n} probes. A method is right when it ranks the item the probe refers to first.

## Accuracy@1

{table(summary, "acc1")}

## Mean reciprocal rank

{table(summary, "mrr")}

## Families

{notes}

## Run

{meta_lines}
"""
