#!/usr/bin/env bash
# Reproduce every ranking-layer result (no LLM, no cost):
#   1. generate the tuning set (seed 7) and the held-out set (seed 8)
#   2. sweep the decay half-life on the tuning set
#   3. run the held-out and hand-written sets at the chosen half-life and the default
set -euo pipefail
cd "$(dirname "$0")/.."
CHOSEN=${CHOSEN:-2}  # minutes, picked from the sweep on the tuning set

uv run caudal-bench generate --seed 7 --out data/generated.jsonl
uv run caudal-bench generate --seed 8 --out data/heldout.jsonl
uv run python data/hand/sessions.py

./scripts/sweep-decay.sh > results/sweep.md
for hl in "$CHOSEN" 13.5; do
  d=$(python3 -c "print(round(1 - 0.5 ** (30 / ($hl * 60)), 5))")
  CAUDAL_DECAY_PER_BUCKET=$d ./scripts/caudal-up.sh >/dev/null 2>&1
  for set in heldout hand; do
    CAUDAL_DECAY_PER_BUCKET=$d uv run caudal-bench rank --sessions "data/$set.jsonl" --name "$set-hl$hl" >/dev/null
  done
done
./scripts/caudal-up.sh >/dev/null 2>&1
echo "done: see results/sweep.md, results/heldout-hl*.md, results/hand-hl*.md"
