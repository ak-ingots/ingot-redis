A command that timed out is not run again: redis-py did it up to ten times, one
`INCR` counting eleven, and `REDIS_DEFAULT_TIMEOUT` lasted eleven times what it
says. A connection lost or refused is still tried again; `_get_options()` may
give a `retry` of its own.
