"""The FastAPI app (contracts/api.md; plan.md § RAG, § Conversation memory, § Telemetry).

Start it with `uvicorn hrbot.api.app:create_app --factory`. The index is opened read-only at
startup; if it cannot be opened the app still starts, `/healthz` answers 503 naming the `index`
check and `/v1/ask` answers 503. Every response carries a fresh `X-Request-ID` and every request
writes one JSON log line on `hrbot.api` that never holds the question, the answer or the principal.

Every answered `/v1/ask` request also leaves an OpenTelemetry span tree (`hrbot.telemetry.otel`);
it reaches Application Insights only when `APPLICATIONINSIGHTS_CONNECTION_STRING` is set.

`/v1/ask` runs the guarded pipeline (`hrbot.rag.pipeline`), or with `mode: agentic` the agent
loop (`hrbot.agent.loop`), which applies the same guardrails. A guardrail refusal is a 200 with
`refused: true` and a `refusal_code`; it is logged by code only and is not kept in memory. Log
lines and the trace pass the PII redactor before they leave the process. A provider that stays
unavailable after its one retry is a 503, and `/healthz` answers 503 naming the `provider` check
when the provider cannot get a token.

The app also serves the Ask UI (`hrbot.ui.routes`; spec 003). For it, `GET /v1/session` tells the
page whether the caller is signed in (204 or 401, and nothing about the caller), every response
carries `X-Content-Type-Options` and `Referrer-Policy`, and `POST /v1/ask` answers 403 to a
request whose `Sec-Fetch-Site` header is neither `same-origin` nor `none`: a session cookie is
sent by the browser on its own, so a page of another site must not be able to ask (D-049). A
caller without that header (curl, the smoke check, the eval) is handled as before.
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
from opentelemetry.trace import TracerProvider
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from hrbot.agent import loop as agent_loop
from hrbot.agent.loop import AgentResult
from hrbot.api.principal import PRINCIPAL_HEADER, Unauthenticated, resolve_principal
from hrbot.config import Settings
from hrbot.guardrails.domain import DomainGate
from hrbot.guardrails.pii import redact
from hrbot.index.store import ProviderMismatchError, SqliteVectorStore
from hrbot.memory.conversation import ConversationMemory
from hrbot.providers import ProviderUnavailable, get_provider
from hrbot.rag import pipeline
from hrbot.rag.pipeline import PipelineResult
from hrbot.telemetry import otel
from hrbot.telemetry.trace import Refusal, Tokens, Trace, TraceStep
from hrbot.ui.routes import COMMON_HEADERS, PAGE_HEADERS, is_page_path, mount_ui

logger = logging.getLogger("hrbot.api")

REQUEST_ID_HEADER = "X-Request-ID"
# On the 204 of `GET /v1/session` when the built-in authentication of the platform is in front of
# the app. It says where the app runs, not who the caller is; the page shows "Sign out" from it.
AUTH_HEADER = "X-HRBot-Auth"
FETCH_SITE_HEADER = "Sec-Fetch-Site"
# The values of a request that the page itself or a person typing the address can cause.
# `same-site` is refused: the default host of a container app shares its site with every other
# container app (research.md R-05).
ALLOWED_FETCH_SITES = frozenset({"same-origin", "none"})
ASK_PATH = "/v1/ask"


def _cross_site(request: Request) -> bool:
    """True for a `POST /v1/ask` that a browser sent from another origin."""
    if request.method != "POST" or request.url.path != ASK_PATH:
        return False
    site = request.headers.get(FETCH_SITE_HEADER)
    return site is not None and site not in ALLOWED_FETCH_SITES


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
    """Make the `hrbot.api` and `hrbot.guardrails` lines reach the console.

    uvicorn configures only its own loggers and leaves the root logger at WARNING without a
    handler, so an INFO record on these loggers would be dropped. Each gets one stderr handler
    that prints the bare message (the JSON line); it is added once, and a handler that the
    embedding application has already set is left alone.
    """
    for target in (logger, pipeline.logger):
        if target.level == logging.NOTSET:
            target.setLevel(logging.INFO)
        if not target.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(message)s"))
            target.addHandler(handler)


def _elapsed_ms(started: float) -> int:
    return max(0, int((time.perf_counter() - started) * 1000))


def _trace(
    result: PipelineResult, *, request_id: str, mode: Literal["rag"], latency_ms: int
) -> Trace:
    """The Trace of one request. Chunks appear by id only and the query is redacted."""
    steps: list[TraceStep] = []
    if result.refused and result.refusal_stage == "input":
        steps.append(TraceStep(kind="guardrail"))
    if result.query is not None and (not result.refused or result.refusal_stage == "output"):
        steps.append(
            TraceStep(
                kind="retrieve",
                sub_query=redact(result.query),
                chunk_ids=[hit.chunk_id for hit in result.retrieved],
            )
        )
    if result.dropped:
        steps.append(
            TraceStep(kind="guardrail", chunk_ids=[hit.chunk_id for hit in result.dropped])
        )
    if result.refused and result.refusal_stage == "output":
        steps.append(TraceStep(kind="guardrail"))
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
    refusal = None
    if result.refused and result.refusal_code and result.refusal_stage:
        refusal = Refusal.model_validate(
            {"code": result.refusal_code, "stage": result.refusal_stage}
        )
    return Trace(
        request_id=request_id, mode=mode, latency_ms=latency_ms, steps=steps, refusal=refusal
    )


def _agent_trace(result: AgentResult, *, request_id: str, latency_ms: int) -> Trace:
    """The Trace of an agentic request: the loop's own steps, already redacted."""
    refusal = None
    if result.refused and result.refusal_code and result.refusal_stage:
        refusal = Refusal.model_validate(
            {"code": result.refusal_code, "stage": result.refusal_stage}
        )
    return Trace(
        request_id=request_id,
        mode="agentic",
        latency_ms=latency_ms,
        steps=list(result.steps),
        refusal=refusal,
    )


def create_app(
    settings: Settings | None = None,
    *,
    provider: Any = None,
    memory: ConversationMemory | None = None,
    tracer_provider: TracerProvider | None = None,
) -> FastAPI:
    """Build the app. `provider` and `memory` default to the configured ones.

    `tracer_provider` (tests) takes the spans instead of the global provider, which is the
    Azure Monitor one when `APPLICATIONINSIGHTS_CONNECTION_STRING` is set and a no-op otherwise.
    """
    settings = settings or Settings()
    _configure_logging()
    otel.configure(settings.applicationinsights_connection_string)
    provider = provider if provider is not None else get_provider(settings)
    memory = (
        memory if memory is not None else ConversationMemory(max_turns=settings.memory_max_turns)
    )
    azure = settings.env == "azure"

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.store = None
        app.state.gate = None
        try:
            app.state.store = SqliteVectorStore(
                settings.index_path,
                provider_id=provider.provider_id,
                model_id=provider.embedding_model,
                dimension=provider.dimension,
                read_only=True,
            )
            # The centroid of the HR-domain gate is computed once, when the index is loaded.
            app.state.gate = pipeline.make_gate(app.state.store, settings)
        except (OSError, sqlite3.Error, ProviderMismatchError) as error:
            app.state.store = None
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
        # FastAPI's own request span is the parent of the `hrbot.ask` span tree. Its log
        # records are off: a validation failure would carry the request body, and the question
        # must not leave the process unredacted. The JSON line below is the request log.
        telemetry={"tracer_provider": tracer_provider, "logs": False},
    )

    @app.middleware("http")
    async def request_log(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = uuid.uuid4().hex
        request.state.request_id = request_id
        request.state.started = time.perf_counter()
        request.state.log_fields = {}
        response: Response
        if _cross_site(request):
            # Before the body is read and before the principal is looked at.
            response = JSONResponse({"detail": "cross-site request refused"}, status_code=403)
        else:
            try:
                response = await call_next(request)
            except Exception:
                logger.exception("unhandled error", extra={"request_id": request_id})
                response = JSONResponse({"detail": "internal error"}, status_code=500)
        response.headers[REQUEST_ID_HEADER] = request_id
        response.headers.update(COMMON_HEADERS)
        if is_page_path(request.url.path):
            response.headers.update(PAGE_HEADERS)
        line = {
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "latency_ms": _elapsed_ms(request.state.started),
            **request.state.log_fields,
        }
        logger.info(redact(json.dumps(line)))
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
        # Azure: a token fetch (cached by azure-identity), never a model call. The stub and
        # test doubles without `reachable` count as reachable.
        reachable = getattr(provider, "reachable", None)
        if reachable is not None and not reachable():
            return JSONResponse(
                {
                    "status": "unavailable",
                    "check": "provider",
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

    @app.get("/v1/session", status_code=204, response_class=Response)
    def session(
        principal_header: Annotated[str | None, Header(alias=PRINCIPAL_HEADER)] = None,
    ) -> Response:
        # 204 or 401, with no body: the page learns only whether to start sign-in (D-044).
        try:
            resolve_principal(principal_header, settings)
        except Unauthenticated:
            raise HTTPException(401, "unauthenticated") from None
        return Response(status_code=204, headers={AUTH_HEADER: "platform"} if azure else None)

    @app.post(ASK_PATH)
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
        store: SqliteVectorStore | None = request.app.state.store
        gate: DomainGate | None = request.app.state.gate
        if store is None or gate is None:
            raise HTTPException(503, "index unavailable")

        conversation_id = body.conversation_id or uuid.uuid4().hex
        history = memory.turns(principal.id, conversation_id)
        result: PipelineResult | AgentResult
        try:
            if body.mode == "agentic":
                # The principal goes to the loop: the leave-balance tool answers for the caller.
                result = agent_loop.run(
                    body.question,
                    store=store,
                    provider=provider,
                    settings=settings,
                    gate=gate,
                    principal=principal,
                    history=history,
                )
            else:
                result = pipeline.run(
                    body.question,
                    store=store,
                    provider=provider,
                    settings=settings,
                    gate=gate,
                    history=history,
                )
        except ProviderUnavailable as error:
            # The reason goes to the log, never to the caller.
            request.state.log_fields = {"mode": body.mode, "provider_status": error.status}
            logger.warning("provider unavailable: %s", error)
            raise HTTPException(503, "provider unavailable") from None
        if not result.refused:
            # A refused request leaves no trace in the conversation.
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
            "refused": result.refused,
            "refusal_code": result.refusal_code,
        }
        # The trace is always built and exported as spans; the caller gets it only with `debug`.
        latency_ms = _elapsed_ms(request.state.started)
        if isinstance(result, AgentResult):
            trace = _agent_trace(result, request_id=request.state.request_id, latency_ms=latency_ms)
        else:
            trace = _trace(
                result, request_id=request.state.request_id, mode="rag", latency_ms=latency_ms
            )
        otel.emit(trace, tracer_provider=tracer_provider)
        return AskResponse(
            answer=result.text,
            citations=citations,
            conversation_id=conversation_id,
            refused=result.refused,
            refusal_code=result.refusal_code,
            trace=trace if body.debug else None,
        )

    mount_ui(app)
    return app
