"""The FastAPI app (contracts/api.md; plan.md § RAG, § Conversation memory, § Telemetry).

Start it with `uvicorn hrbot.api.app:create_app --factory`. The index is opened read-only at
startup; if it cannot be opened the app still starts, `/healthz` answers 503 naming the `index`
check and `/v1/ask` answers 503. Every response carries a fresh `X-Request-ID` and every request
writes one JSON log line on `hrbot.api` that never holds the question, the answer or the principal.
"""

import json
import logging
import sqlite3
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Annotated, Any, Literal

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from hrbot.api.principal import PRINCIPAL_HEADER, Unauthenticated, resolve_principal
from hrbot.config import Settings
from hrbot.index.store import ProviderMismatchError, SqliteVectorStore
from hrbot.memory.conversation import ConversationMemory
from hrbot.providers import get_provider
from hrbot.rag.answer import answer
from hrbot.rag.retrieve import build_query, retrieve
from hrbot.telemetry.trace import Tokens, Trace, TraceStep

logger = logging.getLogger("hrbot.api")

REQUEST_ID_HEADER = "X-Request-ID"


class AskRequest(BaseModel):
    """The body of `POST /v1/ask`."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None
    mode: Literal["rag", "agentic"] = "rag"
    debug: StrictBool = False


class CitationOut(BaseModel):
    """A cited passage."""

    document_id: str
    chunk_id: str
    snippet: str


class AskResponse(BaseModel):
    """The 200 body of `POST /v1/ask`."""

    answer: str
    citations: list[CitationOut]
    conversation_id: str
    refused: bool = False
    refusal_code: str | None = None
    trace: Trace | None = None


def _configure_logging() -> None:
    """Make the `hrbot.api` lines reach the console.

    uvicorn configures only its own loggers and leaves the root logger at WARNING without a
    handler, so an INFO record on `hrbot.api` would be dropped. The logger gets one stderr
    handler that prints the bare message (the JSON line); it is added once, and a handler that
    the embedding application has already set is left alone.
    """
    if logger.level == logging.NOTSET:
        logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)


def _elapsed_ms(started: float) -> int:
    return max(0, int((time.perf_counter() - started) * 1000))


def create_app(
    settings: Settings | None = None,
    *,
    provider: Any = None,
    memory: ConversationMemory | None = None,
) -> FastAPI:
    """Build the app. `provider` and `memory` default to the configured ones."""
    settings = settings or Settings()
    _configure_logging()
    provider = provider if provider is not None else get_provider(settings)
    memory = (
        memory if memory is not None else ConversationMemory(max_turns=settings.memory_max_turns)
    )
    azure = settings.env == "azure"

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.store = None
        try:
            app.state.store = SqliteVectorStore(
                settings.index_path,
                provider_id=provider.provider_id,
                model_id=provider.embedding_model,
                dimension=provider.dimension,
                read_only=True,
            )
        except (OSError, sqlite3.Error, ProviderMismatchError) as error:
            logger.error("index unavailable: %s", error)
        try:
            yield
        finally:
            if app.state.store is not None:
                app.state.store.close()

    app = FastAPI(
        title="hrbot",
        lifespan=lifespan,
        openapi_url=None if azure else "/openapi.json",
        docs_url=None if azure else "/docs",
        redoc_url=None if azure else "/redoc",
    )

    @app.middleware("http")
    async def request_log(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = uuid.uuid4().hex
        request.state.request_id = request_id
        request.state.started = time.perf_counter()
        request.state.log_fields = {}
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("unhandled error", extra={"request_id": request_id})
            response = JSONResponse({"detail": "internal error"}, status_code=500)
        response.headers[REQUEST_ID_HEADER] = request_id
        line = {
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "latency_ms": _elapsed_ms(request.state.started),
            **request.state.log_fields,
        }
        logger.info(json.dumps(line))
        return response

    @app.get("/healthz")
    def healthz(request: Request) -> JSONResponse:
        store: SqliteVectorStore | None = request.app.state.store
        if store is None:
            return JSONResponse(
                {
                    "status": "unavailable",
                    "check": "index",
                    "provider": settings.provider,
                    "env": settings.env,
                },
                status_code=503,
            )
        return JSONResponse(
            {
                "status": "ok",
                "index_chunks": store.count_chunks(),
                "provider": settings.provider,
                "env": settings.env,
            }
        )

    @app.post("/v1/ask")
    def ask(
        body: AskRequest,
        request: Request,
        principal_header: Annotated[str | None, Header(alias=PRINCIPAL_HEADER)] = None,
    ) -> AskResponse:
        # The caller first: an unauthenticated request learns nothing else about the API.
        try:
            principal = resolve_principal(principal_header, settings)
        except Unauthenticated:
            raise HTTPException(401, "unauthenticated") from None
        if body.mode == "agentic":
            raise HTTPException(422, "agentic mode is not available in this stage")
        store: SqliteVectorStore | None = request.app.state.store
        if store is None:
            raise HTTPException(503, "index unavailable")

        conversation_id = body.conversation_id or uuid.uuid4().hex
        history = memory.turns(principal.id, conversation_id)
        previous = memory.last_user_question(principal.id, conversation_id)
        hits = retrieve(
            body.question,
            store=store,
            provider=provider,
            threshold=settings.relevance_threshold,
            previous_question=previous,
        )
        result = answer(
            body.question,
            hits,
            provider,
            history=history,
            temperature=settings.chat_temperature,
        )
        memory.append(principal.id, conversation_id, "user", body.question)
        memory.append(principal.id, conversation_id, "assistant", result.text)

        citations = [
            CitationOut(document_id=c.document_id, chunk_id=c.chunk_id, snippet=c.snippet)
            for c in result.citations
        ]
        request.state.log_fields = {
            "mode": body.mode,
            "citations": len(citations),
            "conversation_id": conversation_id,
        }
        trace: Trace | None = None
        if body.debug:
            steps = [
                TraceStep(
                    kind="retrieve",
                    sub_query=build_query(body.question, previous),
                    chunk_ids=[hit.chunk_id for hit in hits],
                )
            ]
            if result.llm_called:
                usage = result.usage
                steps.append(
                    TraceStep(
                        kind="llm",
                        model=result.model,
                        tokens=(
                            Tokens(prompt=usage.prompt_tokens, completion=usage.completion_tokens)
                            if usage
                            else None
                        ),
                    )
                )
            trace = Trace(
                request_id=request.state.request_id,
                mode=body.mode,
                latency_ms=_elapsed_ms(request.state.started),
                steps=steps,
            )
        return AskResponse(
            answer=result.text,
            citations=citations,
            conversation_id=conversation_id,
            trace=trace,
        )

    return app
