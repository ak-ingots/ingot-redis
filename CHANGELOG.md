# ingot-redis Changelog

ingot-redis is rewritten from scratch starting with 0.2.0; 0.1.0, on PyPI
and TestPyPI since 2021, is the previous implementation.

<!-- towncrier release notes start -->

## [0.11.0] - 2026-12-31
### Changed
- Moved on to ingots 0.43.

## [0.10.0] - 2026-12-26
### Changed
- Moved on to ingots 0.42.

### Fixed
- A command that timed out is not run again: redis-py did it up to ten times, one
  `INCR` counting eleven, and `REDIS_DEFAULT_TIMEOUT` lasted eleven times what it
  says. A connection lost or refused is still tried again; `_get_options()` may
  give a `retry` of its own.

## [0.9.0] - 2026-12-25
### Added
- Added the bootstrap `ingot-redis/project`, a project that uses Redis: its settings and logging units, the project, an entry point and a test, flat or as a package.

### Changed
- On ingots 0.41.

## [0.8.0] - 2026-12-24
### Changed
- On ingots 0.40.

## [0.7.0] - 2026-12-05
### Changed
- On ingots 0.39: the anonymous caller `ANONYMOUS`, with no permissions,
  in place of the provider of the callers; the base of the commands
  running an operation in `ingots.defaults.cli`.

## [0.6.0] - 2026-11-27
### Changed
- On ingots 0.38: the command line a domain of the defaults, its runner
  imported from `ingots.defaults.cli`; the configs printed on configuring
  only when `IS_PRINT_CONFIGS` is on, to the standard error.

## [0.5.0] - 2026-11-24
### Changed
- Moved on to ingots 0.37.

## [0.4.0] - 2026-11-20
### Changed
- Moved on to ingots 0.36.

## [0.3.0] - 2026-11-17
### Changed
- Moved on to ingots 0.35.

## [0.2.0] - 2026-11-16
### Added
- Started ingot-redis, an addon of Ingots for redis-py, for `ingots` 0.34.
  `RedisProject` takes the addon's `RedisSettingsUnit`, whose `RedisConfigs`
  add `REDIS_LOGGING_LEVEL` and `REDIS_DEFAULT_*`, `RedisLoggingUnit`, which
  adds the logger `ingot_redis`, and `RedisUnit`, whose `clients.default` is
  a component holding redis-py's asynchronous `Redis` on `REDIS_DEFAULT_HOST`,
  `_PORT`, `_DB`, `_USER`, `_PASSWORD`, `_IS_TLS`, `_TIMEOUT` and
  `_IS_PING_ON_START`: it pings the server on start, so that a server out of
  reach fails the start, and closes the client at the shutdown. The extra
  `hiredis` is redis-py's. `python -m ingot_redis` runs it on its own.
