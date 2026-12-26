"""The clients without a server, or with one that does not answer."""

import asyncio
import contextlib
import io
import os
import typing as t
import unittest
from unittest import mock

from ingots.defaults.cli import CommandRunner
from ingots.puer import Slot, create_entity
from ingots.testing import ProjectFixture
from redis.asyncio import SSLConnection
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from redis.exceptions import ConnectionError, TimeoutError

from ingot_redis import RedisProject
from ingot_redis.redis import RedisUnit
from ingot_redis.redis.clients import DefaultRedisClient, RedisClientsUnit

HOST = "127.0.0.1"
CLOSED_PORT = "1"
SECRET = "p@ss:w/rd"


class CacheRedisClient(DefaultRedisClient):
    @t.override
    def _get_db(self) -> int:
        return 7

    @t.override
    def _get_options(self) -> dict[str, t.Any]:
        return {"decode_responses": True}


class AppRedisClientsUnit(RedisClientsUnit):
    cache = Slot(CacheRedisClient)


class AppRedisUnit(RedisUnit):
    clients = Slot(AppRedisClientsUnit)


class AppProject(RedisProject):
    redis = Slot(AppRedisUnit)


class ClientTestCase(unittest.IsolatedAsyncioTestCase):
    @t.override
    def setUp(self) -> None:
        # the pauses of redis-py between its attempts to connect
        self.enterContext(mock.patch("redis.asyncio.retry.sleep"))

    async def create(self, **configs: str) -> AppProject:
        configs = {
            "HOST": HOST,
            "PORT": CLOSED_PORT,
            "IS_PING_ON_START": "off",
            **configs,
        }
        return await ProjectFixture(
            AppProject,
            configs={f"REDIS_DEFAULT_{name}": configs[name] for name in configs},
        ).create(self)

    async def test_redis_py_is_given_the_configs(self) -> None:
        project = await self.create(
            HOST="redis.example",
            PORT="6380",
            DB="3",
            USER="app",
            PASSWORD=SECRET,
            TIMEOUT="2.5",
        )
        redis = await project.redis.clients.default
        expected = {
            "host": "redis.example",
            "port": 6380,
            "db": 3,
            "username": "app",
            "password": SECRET,
            "socket_timeout": 2.5,
            "socket_connect_timeout": 2.5,
        }
        given = redis.client.connection_pool.connection_kwargs
        self.assertEqual({name: given[name] for name in expected}, expected)
        self.assertEqual(repr(redis), "<DefaultRedisClient redis.example:6380/3>")

    async def test_no_user_nor_password_is_no_authentication(self) -> None:
        redis = await (await self.create()).redis.clients.default
        given = redis.client.connection_pool.connection_kwargs
        self.assertIsNone(given["username"])
        self.assertIsNone(given["password"])

    async def test_tls_is_by_the_config_the_certificate_verified(self) -> None:
        plain = await (await self.create()).redis.clients.default
        self.assertFalse(
            issubclass(plain.client.connection_pool.connection_class, SSLConnection)
        )
        redis = await (await self.create(IS_TLS="on")).redis.clients.default
        self.assertTrue(
            issubclass(redis.client.connection_pool.connection_class, SSLConnection)
        )
        given = redis.client.connection_pool.connection_kwargs
        self.assertEqual(given["ssl_cert_reqs"], "required")
        self.assertTrue(given["ssl_check_hostname"])

    async def test_another_client_has_its_configs_and_options(self) -> None:
        clients = (await self.create(DB="3")).redis.clients
        for redis, db, is_decoding in (
            (await clients.default, 3, False),
            (await clients.cache, 7, True),
        ):
            with self.subTest(db=db):
                given = redis.client.connection_pool.connection_kwargs
                self.assertEqual(given["db"], db)
                self.assertEqual(given["decode_responses"], is_decoding)

    async def test_a_server_out_of_reach_fails_the_start(self) -> None:
        project = await self.create(IS_PING_ON_START="on")
        with self.assertRaises(ConnectionError):
            await project.redis.clients.default

    async def test_without_the_ping_it_fails_the_first_command(self) -> None:
        project = await self.create(USER="app", PASSWORD=SECRET)
        with self.assertLogs("ingot_redis", "INFO") as logs:
            redis = await project.redis.clients.default
        self.assertEqual(
            [record.getMessage() for record in logs.records],
            [f"{redis!r}: to connect at the first command as app"],
        )
        with self.assertRaises(ConnectionError):
            await redis.client.ping()

    async def test_a_server_that_does_not_answer_fails_the_start(self) -> None:
        # it accepts the connections, then says nothing
        held: list[asyncio.StreamWriter] = []
        server = await asyncio.start_server(
            lambda reader, writer: held.append(writer), HOST
        )
        project = await self.create(
            PORT=str(server.sockets[0].getsockname()[1]),
            IS_PING_ON_START="on",
            TIMEOUT="0.02",
        )
        try:
            with self.assertRaises(TimeoutError):
                async with asyncio.timeout(5):
                    await project.redis.clients.default
        finally:
            server.close()
            for writer in held:
                writer.close()

    async def test_a_start_waits_for_a_silent_server_its_timeout_alone(self) -> None:
        held: list[asyncio.StreamWriter] = []
        server = await asyncio.start_server(
            lambda reader, writer: held.append(writer), HOST
        )
        project = await self.create(
            PORT=str(server.sockets[0].getsockname()[1]),
            IS_PING_ON_START="on",
            TIMEOUT="0.05",
        )
        try:
            with self.assertRaises(TimeoutError):
                async with asyncio.timeout(5):
                    await project.redis.clients.default
            self.assertEqual(len(held), 1)
        finally:
            server.close()
            for writer in held:
                writer.close()

    async def test_the_options_replace_the_retries(self) -> None:
        class OnceClient(DefaultRedisClient):
            @t.override
            def _get_options(self) -> dict[str, t.Any]:
                return {"retry": Retry(NoBackoff(), 0)}

        project = await self.create()
        redis = await create_entity(OnceClient, project, "once")
        retry = redis.client.get_retry()
        assert retry is not None
        self.assertEqual(retry.get_retries(), 0)


class CommandsTestCase(unittest.TestCase):
    def run_project(self, *argv: str) -> str:
        with (
            mock.patch.dict(os.environ, clear=True),
            mock.patch("logging.config.dictConfig"),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            code = CommandRunner(
                RedisProject, ["--config", f"REDIS_DEFAULT_PASSWORD={SECRET}", *argv]
            ).run()
        self.assertEqual(code, 0)
        return out.getvalue()

    def test_the_client_is_a_component_shut_down_late(self) -> None:
        self.assertIn(
            "redis.clients.default: DefaultRedisClient, shutdown order 8\n",
            self.run_project("components", "list"),
        )

    def test_the_password_is_hidden_in_the_listing_and_at_the_start(self) -> None:
        # the configs are printed at the start too, IS_PRINT_CONFIGS being on
        with self.assertLogs(level="DEBUG") as logs:
            out = self.run_project("settings", "list")
        self.assertIn("REDIS_DEFAULT_PASSWORD = ***\n", out)
        self.assertNotIn(SECRET, out + "".join(logs.output))
