"""MCP client: one long-lived MCP server session over stdio, shared by all requests.

The session lives on its own thread and event loop, because the MCP context
managers must be entered and exited by the same task. It reconnects if the server
dies or the configuration changes. Retrying is safe: both tools are read-only.
"""
import asyncio
import os
import sys
import threading

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import get_default_environment, stdio_client

from . import config

CONNECT_TIMEOUT_S = 30
CALL_TIMEOUT_S = 10


class MCPUnavailable(Exception):
    pass


def _params() -> StdioServerParameters:
    server = config.mcp_server()
    if not server.is_file():
        raise MCPUnavailable("MCP server script not found")
    env = {**get_default_environment(), "KNOWLEDGE_DIR": str(config.knowledge_dir())}
    if os.getenv("PYTHONPATH"):
        env["PYTHONPATH"] = os.environ["PYTHONPATH"]
    return StdioServerParameters(command=sys.executable, args=[str(server)], env=env)


class _Connection:
    """Owns the server subprocess in a single task until told to stop."""

    def __init__(self, params: StdioServerParameters):
        self.params = params
        self.stop = asyncio.Event()
        self.ready: asyncio.Future = asyncio.get_running_loop().create_future()
        self.task = asyncio.create_task(self._own())

    async def _own(self):
        try:
            async with stdio_client(self.params, errlog=sys.__stderr__) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    self.ready.set_result(session)
                    await self.stop.wait()
        except Exception as e:  # noqa: BLE001
            if not self.ready.done():
                self.ready.set_exception(e)

    async def close(self):
        self.stop.set()
        done, _ = await asyncio.wait({self.task}, timeout=5)
        if not done:
            self.task.cancel()


# Everything below _loop() runs on the MCP thread only.
_thread_loop: asyncio.AbstractEventLoop | None = None
_start_guard = threading.Lock()
_connection: _Connection | None = None
_connect_lock = asyncio.Lock()


def _loop() -> asyncio.AbstractEventLoop:
    global _thread_loop
    with _start_guard:
        if _thread_loop is None:
            _thread_loop = asyncio.new_event_loop()
            threading.Thread(target=_thread_loop.run_forever, name="mcp-client", daemon=True).start()
    return _thread_loop


async def _connected(params: StdioServerParameters) -> _Connection:
    global _connection
    async with _connect_lock:
        current = _connection
        if current and (current.task.done() or current.params != params):
            await current.close()
            current = _connection = None
        if current is None:
            current = _Connection(params)
            try:
                await asyncio.wait_for(asyncio.shield(current.ready), CONNECT_TIMEOUT_S)
            except BaseException:
                await current.close()
                raise
            _connection = current
        return current


async def _discard(connection: _Connection | None):
    global _connection
    async with _connect_lock:
        if connection is not None and _connection is connection:
            _connection = None
            await connection.close()


async def _use(params: StdioServerParameters, action):
    for attempt in (1, 2):
        connection = None
        try:
            connection = await _connected(params)
            return await asyncio.wait_for(action(connection.ready.result()), CALL_TIMEOUT_S)
        except Exception:
            await _discard(connection)
            if attempt == 2:
                raise


async def _with_session(action):
    params = _params()
    future = asyncio.run_coroutine_threadsafe(_use(params, action), _loop())
    try:
        return await asyncio.wrap_future(future)
    except Exception as e:  # noqa: BLE001
        raise MCPUnavailable(f"MCP server unavailable ({type(e).__name__})") from e


async def close() -> None:
    """Stop the server subprocess (application shutdown)."""
    if _thread_loop is not None:
        await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(_discard(_connection), _thread_loop))


async def list_tools() -> list[dict]:
    async def action(session):
        res = await session.list_tools()
        return [{"name": t.name, "description": t.description or "", "input_schema": t.inputSchema}
                for t in res.tools]

    return await _with_session(action)


async def call_tools(calls: list[tuple[str, dict]]) -> list[tuple[bool, str]]:
    """Run several tool calls on the shared session. Returns (ok, text) per call."""
    async def action(session):
        out = []
        for name, args in calls:
            res = await session.call_tool(name, args)
            text = "\n".join(c.text for c in res.content if getattr(c, "text", None))
            out.append((not res.isError, text))
        return out

    return await _with_session(action)
