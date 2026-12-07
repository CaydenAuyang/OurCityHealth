# v3 pipeline

Python package `och_pipeline`. It reads raw inputs, computes every figure, and writes the files under `v3/data/` described in `v3/docs/BRIEF.md` section 4.

```sh
cd v3/pipeline
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
ruff check . && ruff format --check . && pytest
```

- `config/`: issue list, and later `gates.yml` and the gap thresholds. Model names live in config, never in code.
- `src/och_pipeline/`: the code.
- `tests/`: pytest. Thread 1 adds the trace test and the study reproduction tests.
