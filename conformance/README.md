# Engine conformance cases

Caudal's engine exists in Java (`core-engine/`, used by the server) and in Python (`python/src/caudal/engine.py`, the `caudal` package on PyPI, used by Python apps, the MCP server and the hooks when there is no server). These cases make sure both give the same answers.

- `cases.in.json`: the cases. Each has a config and steps: `apply` (events, each with a `bucket`), `modulate`, and the queries `next`, `focus`, `pathways` (only where the answer doesn't depend on chance) and `edges` (which edges are kept).
- `engine-cases.json`: the same cases with the expected answers, written by `fill_expected.py`.
- Run by `core-engine/src/test/java/io/caudal/core/ConformanceTest.java` and `python/tests/test_engine.py`. Scores must match to 1e-9 and the order exactly.

To add a case: edit `cases.in.json`, run `uv run --project python python conformance/fill_expected.py`, check the new answers by hand, then run both test suites. See [AGENTS.md](../AGENTS.md).
