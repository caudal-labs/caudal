#!/usr/bin/env bash
# Run the ranking layer at several decay rates. Each Caudal space gets the matching
# half-life through PUT /spaces/{id}/settings, so the server and the Python baselines
# decay at the same rate without restarting the server. Results go to results/sweep-hl<minutes>.*
set -euo pipefail
cd "$(dirname "$0")/.."
./scripts/caudal-up.sh >/dev/null 2>&1
for hl in ${HALF_LIVES:-1 2 4 8 13.5 30}; do
  d=$(python3 -c "print(round(1 - 0.5 ** (30 / ($hl * 60)), 5))")
  echo "== half-life ${hl} min (decay-per-bucket $d)" >&2
  uv run caudal-bench rank --decay-per-bucket "$d" --name "sweep-hl${hl}" "$@" >/dev/null
done
uv run python -m caudal_bench.sweep results
