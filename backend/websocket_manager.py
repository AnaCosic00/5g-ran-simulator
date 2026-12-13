"""Event-loop-owned sockets with one ordered, bounded outbox per client."""

import asyncio
from collections.abc import Callable
from contextlib import suppress

from fastapi import WebSocket


class WebSocketManager:
    def __init__(self) -> None:
        self._closing: set[asyncio.Task] = set()
        self._clients: dict[WebSocket, asyncio.Queue[str]] = {}
        self._writers: dict[WebSocket, asyncio.Task] = {}

    @property
    def count(self) -> int:
        return len(self._clients)

    async def connect(self, socket: WebSocket, initial: Callable[[], str]) -> None:
        await socket.accept()
        # Register and snapshot without yielding, so no broadcast can pass the greeting.
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=16)
        queue.put_nowait(initial())
        self._clients[socket] = queue
        self._writers[socket] = asyncio.create_task(self._send(socket, queue))

    async def _send(self, socket: WebSocket, queue: asyncio.Queue[str]) -> None:
        try:
            while True:
                message = await queue.get()
                async with asyncio.timeout(2):
                    await socket.send_text(message)
        except Exception:
            # Transport errors and timeouts affect only this socket.
            self._clients.pop(socket, None)
            await self._close(socket, 1013)
        finally:
            self._writers.pop(socket, None)

    @staticmethod
    async def _close(socket: WebSocket, code: int) -> None:
        with suppress(Exception):
            async with asyncio.timeout(1):
                await socket.close(code=code)

    def broadcast(self, message: str) -> None:
        for socket, queue in list(self._clients.items()):
            try:
                queue.put_nowait(message)
            except asyncio.QueueFull:
                # Disconnect instead of silently losing handover events.
                self._clients.pop(socket)
                self._writers[socket].cancel()
                self._closing_task(socket)

    def _closing_task(self, socket: WebSocket) -> None:
        task = asyncio.create_task(self._close(socket, 1013))
        self._closing.add(task)
        task.add_done_callback(self._closing.discard)

    async def disconnect(self, socket: WebSocket) -> None:
        self._clients.pop(socket, None)
        writer = self._writers.pop(socket, None)
        if writer:
            writer.cancel()
            await asyncio.gather(writer, return_exceptions=True)

    async def shutdown(self) -> None:
        sockets = list(self._clients)
        await asyncio.gather(*(self.disconnect(socket) for socket in sockets))
        await asyncio.gather(*(self._close(socket, 1001) for socket in sockets))
        await asyncio.gather(*self._closing, *self._writers.values(), return_exceptions=True)
