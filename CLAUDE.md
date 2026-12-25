# CLAUDE.md

Guidance for Claude Code in this repository. Keep it under 200 lines and do not
repeat what README, `docs/` or the ADRs say: link to them.

## What this is

`ingot-redis`: an addon of [Ingots](https://github.com/ak-ingots/ingots) for
redis-py. A connection wrapper, not an SDK: redis-py is given as it is.
A library (ADR 0003), Python >= 3.14, part of the
[ak-ingots](https://github.com/ak-ingots) ecosystem; the meta repository
`ingots-libs` holds the ecosystem-wide decisions in `docs/adr/`.

## Layout

- `project.py`: `RedisProject`, with `RedisSettingsUnit` (`settings/`, the
  configs `REDIS_*` in `settings/configs.py`) and `RedisLoggingUnit`
  (`logging/`, the logger `ingot_redis`).
- `redis/`: the Redis unit; `clients/` the clients, `BaseRedisClient`, a
  component holding redis-py's `redis.asyncio.Redis`, with hooks for its
  configs; `DefaultRedisClient` on `REDIS_DEFAULT_*`.
- `py_bootstrap/`, the domain `ingot-redis` of `bootstrap`: `project/`
  (`ingot-redis/project`, including `ingots/project` and owning its files
  that differ: `project.py`, `settings.py`, `logging.py`), its templates and
  the test of each in `tests/py_bootstrap/`; the `Params` are those of
  `ingots.py_bootstrap`; the templates are plain, and no tool of the checks
  reads them (`*.tmpl`).
- `tests/test_readme.py` runs the README for consumers; `make integration`
  runs `tests/test_server.py` against the Redis of `docker-compose.yml`, in
  `make check` too: it needs Docker. `python -m ingot_redis` runs the addon
  on its own (prefix `INGOT`).

## Commands

Everything goes through `make` (run `make` alone for the target list); uv
provides the environments and interpreters.

```bash
make check        # what CI runs: lint, test, coverage, wheel-test, integration, cl-check
make lint         # black --check, isort --check, flake8, mypy --strict
make test         # unittest on the working tree
make coverage     # the same under coverage; fails below 99%
make wheel-test   # unittest on the built wheel, PYTHONS="3.14 3.15"
make integration  # tests.test_server against Redis in Docker
make format       # isort, black
```

One test: `uv run python -m unittest tests.test_canary.CanaryTestCase`.

## Rules

The rules of every package, the commits, GitHub, the releases, the code
and the comments, are in the `CLAUDE.md` of the meta repository
(`ingots-libs`, next to this one) and in its `docs/adr/`. Of this package:

- Versions start at 0.2.0: the name holds an older release, 0.1.0 of 2021
  on PyPI and TestPyPI, and a version is published only once.
- The supported interpreters are listed in three places with nothing linking
  them: `PYTHONS` in the Makefile, the classifiers and the `wheel` matrix in
  `.github/workflows/ci.yml`. Change them together.
- A unit lives in the `__init__.py` of its package, as in `ingots.defaults`,
  and a class takes the prefix `Redis`, so that an application imports it
  under its own name.

## Design

The settings it extends are documented in `ingots`:
`docs/defaults/settings.md` and `docs/defaults/addon.md`.
