"""Command line: `caudal-bench generate | rank`."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from . import generate as gen
from .client import Caudal
from .methods import DEFAULT_DECAY_PER_BUCKET, all_methods, half_life_minutes
from .model import load_sessions, save_sessions, validate
from .rank import run, summarize, to_rows
from .report import markdown

HERE = Path(__file__).resolve().parent.parent


def cmd_generate(args) -> None:
    sessions = gen.generate(args.per_family, args.seed)
    save_sessions(sessions, Path(args.out))
    probes = sum(len(s.probes) for s in sessions)
    print(f"wrote {len(sessions)} sessions, {probes} probes to {args.out}")


def cmd_rank(args) -> None:
    sessions = load_sessions(Path(args.sessions))
    for s in sessions:
        validate(s, check_gold=False)
    client = None
    if not args.no_caudal:
        client = Caudal(args.caudal_url, args.api_key)
        client.check_event_clock()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    methods = all_methods(client, run_id, args.decay_per_bucket)

    def progress(i, n):
        if i % 50 == 0 or i == n:
            print(f"  {i}/{n} sessions", file=sys.stderr, flush=True)

    started = time.time()
    outcomes = run(sessions, methods, progress)
    summary = summarize(outcomes)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    name = args.name or Path(args.sessions).stem
    (out / f"{name}.outcomes.jsonl").write_text("".join(json.dumps(r) + "\n" for r in to_rows(outcomes)))
    (out / f"{name}.summary.json").write_text(json.dumps(summary, indent=2))
    meta = {
        "sessions": args.sessions,
        "mentions": "extracted by Claude Haiku 5.5" if "extracted" in args.sessions else "oracle labels",
        "decay-per-bucket": f"{args.decay_per_bucket} (half-life {half_life_minutes(args.decay_per_bucket):.1f} min)",
        "caudal": args.caudal_url if client else "not used",
        "seconds": round(time.time() - started, 1),
    }
    report = markdown(f"Ranking layer: {name}", summary, meta)
    (out / f"{name}.md").write_text(report)
    print(report)
    if client:
        client.close()


def _confirm(dollars: float, yes: bool) -> bool:
    print(f"estimated cost: about ${dollars:.2f}")
    if yes:
        return True
    print("dry run: nothing was sent. Add --yes to run.")
    return False


def cmd_extract(args) -> None:
    from .extract import estimate, extract_session, quality
    from .llm import Claude, estimate_dollars

    sessions = load_sessions(Path(args.sessions))
    if args.limit:
        sessions = sessions[: args.limit]
    calls = estimate(sessions)
    print(f"{len(calls)} extraction calls to Claude Haiku 5.5 for {len(sessions)} sessions")
    if not _confirm(estimate_dollars(calls), args.yes):
        return
    claude = Claude(HERE / ".cache" / "llm")
    extracted = []
    for i, s in enumerate(sessions, 1):
        extracted.append(extract_session(claude, s))
        if i % 25 == 0 or i == len(sessions):
            print(f"  {i}/{len(sessions)} sessions; {claude.usage.line()}", file=sys.stderr)
    out = Path(args.out or str(Path(args.sessions).with_suffix("")) + ".extracted.jsonl")
    save_sessions(extracted, out)
    q = quality(sessions, extracted)
    print(f"wrote {out}\nextraction quality against the oracle labels:")
    for k, v in q.items():
        print(f"  {k:<10} precision {v['precision']:.2f}  recall {v['recall']:.2f}  ({v['oracle']} in oracle)")
    (Path(args.results) / f"{out.stem}.quality.json").write_text(json.dumps(q, indent=2))
    print(claude.usage.line())


def cmd_answer(args) -> None:
    from statistics import mean

    from .answer import STRATEGIES, contexts, estimate, run_jobs
    from .llm import Claude, estimate_dollars
    from .rank import bootstrap_ci

    sessions = load_sessions(Path(args.sessions))
    if args.limit:
        sessions = sessions[: args.limit]
    client = None
    if not args.no_caudal:
        client = Caudal(args.caudal_url, args.api_key)
        client.check_event_clock()
    strategies = tuple(s for s in STRATEGIES if client or not s.startswith("caudal"))
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    jobs = [j for s in sessions
            for j in contexts(s, client, run_id, args.decay_per_bucket, args.budget, strategies)]
    print(f"{len(jobs)} answer calls to Claude Sonnet 5.5 ({len(strategies)} strategies)")
    if not _confirm(estimate_dollars(estimate(jobs)), args.yes):
        return
    claude = Claude(HERE / ".cache" / "llm")
    rows = run_jobs(claude, jobs)

    name = args.name or Path(args.sessions).stem + ".answers"
    out = Path(args.results)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    families = sorted({r["family"] for r in rows}, key=lambda f: (f not in gen.FAMILIES, f))
    n_probes = len({r["probe"] for r in rows})
    n_stated = len({r["probe"] for r in rows if r["value_stated"]})
    lines = [f"# Answering layer: {name}", "",
             f"{n_probes} probes, context budget {args.budget} turns (`full` has every turn).", "",
             "- **item**: Claude Sonnet 5.5 names the item the probe refers to (all probes).",
             f"- **value**: the answer contains the gold value ({n_stated} probes whose value the "
             "conversation states before the probe).", "",
             "| strategy | avg turns | " + " | ".join(f"item: {f}" for f in families)
             + " | **item, all** (95% CI) | **value** (95% CI) |",
             "|---|---:|" + "---:|" * (len(families) + 2)]
    for strat in strategies:
        mine = [r for r in rows if r["strategy"] == strat]
        cells = []
        for f in families:
            vals = [float(r["item_correct"]) for r in mine if r["family"] == f]
            cells.append(f"{mean(vals):.2f}" if vals else "")
        items = [float(r["item_correct"]) for r in mine]
        values = [float(r["value_correct"]) for r in mine if r["value_stated"]]
        (ilo, ihi), (vlo, vhi) = bootstrap_ci(items), bootstrap_ci(values)
        turns = mean(r["turns"] for r in mine)
        lines.append(f"| {strat} | {turns:.1f} | " + " | ".join(cells)
                     + f" | **{mean(items):.2f}** ({ilo:.2f}–{ihi:.2f})"
                     + (f" | **{mean(values):.2f}** ({vlo:.2f}–{vhi:.2f}) |" if values else " | |"))
    lines += ["", f"- sessions: `{args.sessions}`", f"- {claude.usage.line()}"]
    report = "\n".join(lines) + "\n"
    (out / f"{name}.md").write_text(report)
    print(report)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="caudal-bench")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="write a seeded set of sessions")
    g.add_argument("--per-family", type=int, default=50)
    g.add_argument("--seed", type=int, default=7)
    g.add_argument("--out", default=str(HERE / "data" / "generated.jsonl"))
    g.set_defaults(func=cmd_generate)

    r = sub.add_parser("rank", help="run the ranking layer (no LLM)")
    r.add_argument("--sessions", default=str(HERE / "data" / "generated.jsonl"),
                   help="a .jsonl file, or a folder of .json sessions")
    r.add_argument("--caudal-url", default="http://localhost:18080")
    r.add_argument("--api-key", default=None)
    r.add_argument("--no-caudal", action="store_true", help="run only the Python baselines")
    r.add_argument("--decay-per-bucket", type=float,
                   default=float(os.environ.get("CAUDAL_DECAY_PER_BUCKET", DEFAULT_DECAY_PER_BUCKET)),
                   help="decay for every method; Caudal spaces get the same half-life through "
                        "PUT /spaces/{id}/settings (default: $CAUDAL_DECAY_PER_BUCKET or 0.0253)")
    r.add_argument("--out", default=str(HERE / "results"))
    r.add_argument("--name", default=None)
    r.set_defaults(func=cmd_rank)

    def llm_args(sp):
        sp.add_argument("--sessions", default=str(HERE / "data" / "heldout.jsonl"))
        sp.add_argument("--limit", type=int, default=0, help="only the first N sessions")
        sp.add_argument("--yes", action="store_true", help="spend money; without it, only estimate")
        sp.add_argument("--results", default=str(HERE / "results"))

    e = sub.add_parser("extract", help="label turns with Claude Haiku 5.5 (costs money)")
    llm_args(e)
    e.add_argument("--out", default=None)
    e.set_defaults(func=cmd_extract)

    a = sub.add_parser("answer", help="answer probes with Claude Sonnet 5.5 (costs money)")
    llm_args(a)
    a.add_argument("--budget", type=int, default=6, help="context turns per strategy")
    a.add_argument("--caudal-url", default="http://localhost:18080")
    a.add_argument("--api-key", default=None)
    a.add_argument("--no-caudal", action="store_true")
    a.add_argument("--name", default=None)
    a.add_argument("--decay-per-bucket", type=float,
                   default=float(os.environ.get("CAUDAL_DECAY_PER_BUCKET", DEFAULT_DECAY_PER_BUCKET)))
    a.set_defaults(func=cmd_answer)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
