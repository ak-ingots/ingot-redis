"""
The client against a real Redis: run by ``make integration``, which starts
the server of ``docker-compose.yml`` and sets ``INGOT_REDIS_TEST_PORT``;
skipped without it.
"""

import ast
import asyncio
import contextlib
import inspect
import os
import pathlib
import re
import typing as t
import unittest

from ingots.testing import ProjectFixture, ProjectTestCase
from redis.exceptions import AuthenticationError, NoPermissionError, TimeoutError

from ingot_redis import RedisProject

PORT = os.environ.get("INGOT_REDIS_TEST_PORT", "")
SECRET = "p@ss:w/rd"
CONFIGS: t.Final = {
    "REDIS_DEFAULT_HOST": "127.0.0.1",
    "REDIS_DEFAULT_PORT": PORT,
    "REDIS_DEFAULT_USER": "ingot",
    "REDIS_DEFAULT_PASSWORD": SECRET,
    "REDIS_DEFAULT_TIMEOUT": "5",
}
README = pathlib.Path(__file__).parent.parent / "README.md"
EXAMPLE = re.compile(r"^```python\n(redis = await .*?)^```$", re.M | re.S)


@unittest.skipUnless(PORT, "no Redis: run make integration")
class ServerTestCase(ProjectTestCase):
    project = ProjectFixture(RedisProject, configs=CONFIGS)

    @t.override
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        self.client = (await self.project.redis.clients.default).client
        self.addAsyncCleanup(self.clean)

    async def clean(self) -> None:
        await self.client.flushdb()
        await self.client.acl_deluser("mute")

    async def create(self, **configs: str) -> RedisProject:
        """Another project, a client of the same server."""
        return await ProjectFixture(
            RedisProject, configs={**CONFIGS, **configs}
        ).create(self)

    async def count_connections(self, user: str) -> int:
        clients = await self.client.client_list()
        return sum(client["user"] == user for client in clients)

    async def test_the_example_of_the_readme_runs(self) -> None:
        [example] = EXAMPLE.findall(README.read_text())
        code = compile(
            example, "README.md", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT
        )
        names: dict[str, t.Any] = {"self": self}
        running = eval(code, names)
        self.assertTrue(inspect.iscoroutine(running))
        await running
        self.assertEqual(names["greeting"], b"hello")

    async def test_a_wrong_password_fails_the_start_and_is_not_told(self) -> None:
        project = await self.create(REDIS_DEFAULT_PASSWORD="wr0ng")
        with self.assertRaises(AuthenticationError) as caught:
            await project.redis.clients.default
        self.assertNotIn("wr0ng", str(caught.exception))

    async def test_a_ping_refused_leaves_no_connection(self) -> None:
        await self.client.acl_setuser(
            "mute", enabled=True, nopass=True, commands=["+@all", "-ping"]
        )
        project = await self.create(REDIS_DEFAULT_USER="mute")
        with self.assertRaises(NoPermissionError):
            await project.redis.clients.default
        async with asyncio.timeout(5):
            while await self.count_connections("mute"):
                await asyncio.sleep(0.01)

    async def test_the_shutdown_closes_every_connection(self) -> None:
        project = await self.create()
        before = await self.count_connections("ingot")
        with self.assertLogs("ingot_redis", "INFO") as logs:
            redis = await project.redis.clients.default
            async with redis.client.pubsub() as held:
                await held.subscribe("news")
                await redis.client.ping()
                self.assertEqual(await self.count_connections("ingot"), before + 2)
                await project._do_shut_down()
                async with asyncio.timeout(5):
                    while await self.count_connections("ingot") > before:
                        await asyncio.sleep(0.01)
        self.assertEqual(
            [record.getMessage() for record in logs.records],
            [f"{redis!r}: connected as ingot", f"{redis!r}: closed"],
        )

    async def test_a_command_cancelled_leaves_its_reply_to_no_other(self) -> None:
        await self.client.mset({"a": b"1", "b": b"2"})

        async def read() -> None:
            for _ in range(50):
                await self.client.get("a")

        # a reply is too fast to be cut by a time: by the steps of the loop
        # instead, over more than one command
        for steps in range(1, 60):
            with self.subTest(steps):
                task = asyncio.create_task(read())
                for _ in range(steps):
                    await asyncio.sleep(0)
                self.assertFalse(task.done())
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await asyncio.wait_for(task, 5)
                async with asyncio.timeout(5):
                    self.assertEqual(await self.client.get("b"), b"2")

    async def test_a_connection_closed_by_the_server_is_replaced(self) -> None:
        other = (await (await self.create()).redis.clients.default).client
        for connection_id in (await other.client_id(), await other.client_id()):
            await self.client.client_kill_filter(_id=str(connection_id))
        async with asyncio.timeout(5):
            self.assertTrue(await other.ping())

    async def test_a_command_that_timed_out_is_not_run_again(self) -> None:
        async def serve(
            reader: asyncio.StreamReader, writer: asyncio.StreamWriter
        ) -> None:
            """Between the client and Redis, losing the reply to INCR."""
            up_reader, up_writer = await asyncio.open_connection("127.0.0.1", PORT)
            is_lost = False

            async def reply() -> None:
                while data := await up_reader.read(65536):
                    if not is_lost:
                        writer.write(data)

            replies = asyncio.create_task(reply())
            while data := await reader.read(65536):
                is_lost = is_lost or b"INCR" in data
                up_writer.write(data)
            up_writer.close()
            writer.close()
            await replies

        server = await asyncio.start_server(serve, "127.0.0.1")
        self.addCleanup(server.close)
        project = await self.create(
            REDIS_DEFAULT_PORT=str(server.sockets[0].getsockname()[1]),
            REDIS_DEFAULT_TIMEOUT="0.1",
        )
        redis = await project.redis.clients.default
        with self.assertRaises(TimeoutError):
            await redis.client.incr("runs")
        self.assertEqual(await self.client.get("runs"), b"1")
