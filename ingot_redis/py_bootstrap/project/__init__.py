"""A project that runs Redis: the settings, the logging and the project of an
application or a package, over `ingots/project`."""

__all__ = ("DESCRIPTION", "INCLUDES", "NEXT_STEPS", "Params")

from py_bootstrap import params

DESCRIPTION = (
    "A project that uses Redis: its settings and logging units over those of "
    "the addon, the project, an entry point and a test; with no name, a flat "
    "application"
)

INCLUDES = ["ingots/project"]

NEXT_STEPS = """
Install the addon (`uv add ingot-redis`, and `"ingot-redis[hiredis]"` for the
parser in C). The project holds the default client, the component
`redis.clients.default`, on `REDIS_DEFAULT_HOST`, `REDIS_DEFAULT_PORT` and
the rest of the `REDIS_*` configs, read with the prefix of the project
(`APP_` of a flat application, `INGOT_` of a package, which inherits its
project's prefix); it pings the server on start. See them and the client:

    @RUN_COMMAND@ settings list
    @RUN_COMMAND@ components list

The project needs no unit of its own for Redis; another client is a subclass
of `BaseRedisClient` in a slot of a subclass of `RedisClientsUnit`, set as
`clients` of a subclass of `RedisUnit` (see the README of the addon).
"""


class Params(params.Params):
    """Everything comes from `ingots/project`."""
