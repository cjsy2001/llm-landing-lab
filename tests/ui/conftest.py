"""Browser tests (marker `ui`): a local server with the stub provider and a request recorder.

The server is the real app (`create_app`) on a free port of 127.0.0.1, with the stub index of the
root conftest (a temporary file, never `data/index/`). It is wrapped in a small ASGI recorder
that keeps the JSON body of every `POST /v1/ask`, so a test can check what the page sent without
a browser API for request inspection (research.md R-07).
"""

import json
import socket
import threading
import time
from collections.abc import Awaitable, Callable, Iterator, MutableMapping
from pathlib import Path
from typing import Any

import pytest
import uvicorn

from hrbot.api.app import create_app
from hrbot.config import Settings

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
App = Callable[[Scope, Receive, Send], Awaitable[None]]


class AskRecorder:
    """ASGI wrapper that remembers the body of each `POST /v1/ask`, parsed as JSON."""

    def __init__(self, app: App) -> None:
        self._app = app
        self._lock = threading.Lock()
        self._bodies: list[Any] = []

    @property
    def bodies(self) -> list[Any]:
        """The recorded bodies, oldest first. Text that is not JSON is kept as a string."""
        with self._lock:
            return list(self._bodies)

    def clear(self) -> None:
        with self._lock:
            self._bodies.clear()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not (
            scope["type"] == "http" and scope["method"] == "POST" and scope["path"] == "/v1/ask"
        ):
            await self._app(scope, receive, send)
            return
        chunks: list[bytes] = []

        async def recording_receive() -> Message:
            message = await receive()
            if message["type"] == "http.request":
                chunks.append(message.get("body", b""))
                if not message.get("more_body", False):
                    raw = b"".join(chunks).decode("utf-8", errors="replace")
                    try:
                        body: Any = json.loads(raw)
                    except ValueError:
                        body = raw
                    with self._lock:
                        self._bodies.append(body)
            return message

        await self._app(scope, recording_receive, send)


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="session")
def ask_recorder(corpus_index: Path) -> Iterator[tuple[str, AskRecorder]]:
    """Start the app once per session; yields its base URL and the recorder."""
    settings = Settings(env="local", provider="stub", index_path=corpus_index)
    recorder = AskRecorder(create_app(settings))
    port = _free_port()
    server = uvicorn.Server(
        uvicorn.Config(recorder, host="127.0.0.1", port=port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 30
    while not server.started:
        if not thread.is_alive() or time.monotonic() > deadline:
            raise RuntimeError("the fixture server did not start")
        time.sleep(0.05)
    try:
        yield f"http://127.0.0.1:{port}", recorder
    finally:
        server.should_exit = True
        thread.join(timeout=10)


@pytest.fixture(scope="session")
def base_url(ask_recorder: tuple[str, AskRecorder]) -> str:
    """The address pytest-playwright resolves relative `page.goto` calls against."""
    return ask_recorder[0]


@pytest.fixture
def recorder(ask_recorder: tuple[str, AskRecorder]) -> AskRecorder:
    """The recorder, emptied before each test."""
    ask_recorder[1].clear()
    return ask_recorder[1]
