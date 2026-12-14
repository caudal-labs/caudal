#!/usr/bin/env bash
# Run the ranking layer at several decay rates. For each half-life, restart Caudal
# with the matching caudal.decay-per-bucket, so the server and the Python baselines
# decay at the same rate. Results go to results/sweep-hl<minutes>.*
set -euo pipefail
cd "$(dirname "$0")/.."
for hl in ${HALF_LIVES:-1 2 4 8 13.5 30}; do
  d=$(python3 -c "print(round(1 - 0.5 ** (30 / ($hl * 60)), 5))")
  echo "== half-life ${hl} min (decay-per-bucket $d)" >&2
  CAUDAL_DECAY_PER_BUCKET=$d ./scripts/caudal-up.sh >/dev/null 2>&1
  CAUDAL_DECAY_PER_BUCKET=$d uv run caudal-bench rank --name "sweep-hl${hl}" "$@" >/dev/null
done
./scripts/caudal-up.sh >/dev/null 2>&1  # back to the default rate
uv run python -m caudal_bench.sweep results
