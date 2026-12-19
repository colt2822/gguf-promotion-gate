# Contributing

Keep `pytest -q` 100% offline with synthetic evaluation reports only. Never restart live services from the gate.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install . pytest
pytest -q
```

Submit contributions under Apache-2.0.
