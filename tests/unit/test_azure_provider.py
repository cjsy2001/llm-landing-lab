"""AzureOpenAIProvider: keyless calls whose content-filter outcomes fail closed (T024).

No test reaches the network: the SDK gets an `httpx2.MockTransport`, and the token comes from
a fake provider. The SDK's own retry is exercised with `retry-after-ms: 1`, so it does not sleep.
"""

import json
from collections.abc import Callable
from typing import Any

import httpx2
import numpy as np
import pytest

from hrbot.config import Settings
from hrbot.providers import get_provider
from hrbot.providers.azure_openai import TOKEN_SCOPE, AzureOpenAIProvider
from hrbot.providers.base import ChatProvider, EmbeddingProvider, ToolCall, Usage
from hrbot.providers.errors import GuardrailRefusal, ProviderUnavailable

# The setting holds the v1 base URL, as Terraform and .env.example write it.
ENDPOINT = "https://llmlab-test.openai.azure.com/openai/v1/"
DIMENSION = 4
MESSAGES = [{"role": "user", "content": "How many vacation days do I get?"}]
NO_SLEEP = {"retry-after-ms": "1"}

Handler = Callable[[httpx2.Request], httpx2.Response]


class Recorder:
    """A mock transport handler that answers from a script and keeps every request."""

    def __init__(self, *responses: httpx2.Response) -> None:
        self.responses = list(responses)
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        index = min(len(self.requests), len(self.responses)) - 1
        return self.responses[index]

    def body(self, index: int = -1) -> dict[str, Any]:
        parsed: dict[str, Any] = json.loads(self.requests[index].content)
        return parsed


def make_provider(handler: Handler, **kwargs: Any) -> AzureOpenAIProvider:
    kwargs.setdefault("token_provider", lambda: "fake-token")
    return AzureOpenAIProvider(
        endpoint=ENDPOINT,
        chat_deployment="chat",
        embed_deployment="embed",
        dimension=DIMENSION,
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
        **kwargs,
    )


def completion(
    content: str | None = "You get 18 days [1].",
    *,
    finish_reason: str = "stop",
    choice_filter: dict[str, Any] | None = None,
    prompt_filter: dict[str, Any] | None = None,
    tool_calls: list[dict[str, Any]] | None = None,
) -> httpx2.Response:
    message: dict[str, Any] = {"role": "assistant", "content": content}
    if tool_calls is not None:
        message["tool_calls"] = tool_calls
    safe = {"hate": {"filtered": False, "severity": "safe"}}
    body = {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "created": 1,
        "model": "gpt-5.4-mini-2026-03-17",
        "choices": [
            {
                "index": 0,
                "finish_reason": finish_reason,
                "message": message,
                "content_filter_results": safe if choice_filter is None else choice_filter,
            }
        ],
        "prompt_filter_results": [
            {
                "prompt_index": 0,
                "content_filter_results": safe if prompt_filter is None else prompt_filter,
            }
        ],
        "usage": {"prompt_tokens": 41, "completion_tokens": 9, "total_tokens": 50},
    }
    return httpx2.Response(200, json=body)


def embeddings(*vectors: list[float], reverse: bool = False) -> httpx2.Response:
    data = [{"object": "embedding", "index": i, "embedding": v} for i, v in enumerate(vectors)]
    if reverse:
        data.reverse()
    body = {
        "object": "list",
        "model": "text-embedding-3-small",
        "data": data,
        "usage": {"prompt_tokens": 3, "total_tokens": 3},
    }
    return httpx2.Response(200, json=body)


def error(status: int, code: str, **headers: str) -> httpx2.Response:
    body = {"error": {"message": f"error {code}", "type": None, "param": None, "code": code}}
    return httpx2.Response(status, json=body, headers=headers)


FILTER_UNAVAILABLE = {
    "error": {"code": "content_filter_error", "message": "The contents are not filtered"}
}


# --- interface and request shape -----------------------------------------------------------


def test_implements_both_protocols() -> None:
    provider = make_provider(Recorder(completion()))
    assert isinstance(provider, ChatProvider)
    assert isinstance(provider, EmbeddingProvider)
    assert provider.provider_id == "azure"
    assert provider.chat_model == "chat"
    assert provider.embedding_model == "embed"
    assert provider.dimension == DIMENSION


def test_chat_goes_to_the_v1_api_with_a_bearer_token() -> None:
    recorder = Recorder(completion())
    result = make_provider(recorder).complete(MESSAGES)
    request = recorder.requests[0]
    assert str(request.url) == f"{ENDPOINT}chat/completions"
    assert request.headers["authorization"] == "Bearer fake-token"
    assert "api-key" not in request.headers
    assert recorder.body()["model"] == "chat"
    assert recorder.body()["messages"] == MESSAGES
    assert result.content == "You get 18 days [1]."
    assert result.finish_reason == "stop"


def test_an_endpoint_without_the_trailing_slash_is_accepted() -> None:
    recorder = Recorder(completion())
    provider = AzureOpenAIProvider(
        endpoint=ENDPOINT.rstrip("/"),
        chat_deployment="chat",
        embed_deployment="embed",
        token_provider=lambda: "fake-token",
        http_client=httpx2.Client(transport=httpx2.MockTransport(recorder)),
    )
    provider.complete(MESSAGES)
    assert str(recorder.requests[0].url) == f"{ENDPOINT}chat/completions"


def test_the_token_is_fetched_for_every_request() -> None:
    tokens = iter(["token-1", "token-2"])
    recorder = Recorder(completion())
    provider = make_provider(recorder, token_provider=lambda: next(tokens))
    provider.complete(MESSAGES)
    provider.complete(MESSAGES)
    sent = [request.headers["authorization"] for request in recorder.requests]
    assert sent == ["Bearer token-1", "Bearer token-2"]


def test_model_and_usage_are_returned_for_the_trace() -> None:
    result = make_provider(Recorder(completion())).complete(MESSAGES)
    assert result.model == "gpt-5.4-mini-2026-03-17"
    assert result.usage == Usage(prompt_tokens=41, completion_tokens=9)


# --- temperature ---------------------------------------------------------------------------


def test_temperature_is_left_out_when_none() -> None:
    recorder = Recorder(completion())
    make_provider(recorder).complete(MESSAGES, temperature=None)
    assert "temperature" not in recorder.body()


def test_temperature_is_left_out_by_default() -> None:
    recorder = Recorder(completion())
    make_provider(recorder).complete(MESSAGES)
    assert "temperature" not in recorder.body()


def test_temperature_is_sent_when_given() -> None:
    recorder = Recorder(completion())
    make_provider(recorder).complete(MESSAGES, temperature=0.0)
    assert recorder.body()["temperature"] == 0.0


# --- content filter: all three outcomes are refusals ---------------------------------------


def test_http_400_content_filter_is_a_refusal() -> None:
    recorder = Recorder(error(400, "content_filter"))
    with pytest.raises(GuardrailRefusal) as raised:
        make_provider(recorder).complete(MESSAGES)
    assert raised.value.code == "content_filter"
    assert len(recorder.requests) == 1  # a filtered prompt is not retried


def test_finish_reason_content_filter_is_a_refusal() -> None:
    recorder = Recorder(completion("partial ans", finish_reason="content_filter"))
    with pytest.raises(GuardrailRefusal) as raised:
        make_provider(recorder).complete(MESSAGES)
    assert raised.value.code == "content_filter"


def test_filter_unavailable_on_the_completion_is_a_refusal() -> None:
    """The service answers unfiltered with `content_filter_error`; the app closes that."""
    recorder = Recorder(completion(choice_filter=FILTER_UNAVAILABLE))
    with pytest.raises(GuardrailRefusal) as raised:
        make_provider(recorder).complete(MESSAGES)
    assert raised.value.code == "content_filter_error"


def test_filter_unavailable_on_the_prompt_is_a_refusal() -> None:
    recorder = Recorder(completion(prompt_filter=FILTER_UNAVAILABLE))
    with pytest.raises(GuardrailRefusal) as raised:
        make_provider(recorder).complete(MESSAGES)
    assert raised.value.code == "content_filter_error"


def test_a_refusal_never_carries_the_model_text() -> None:
    recorder = Recorder(completion("SECRET-TEXT", choice_filter=FILTER_UNAVAILABLE))
    with pytest.raises(GuardrailRefusal) as raised:
        make_provider(recorder).complete(MESSAGES)
    assert "SECRET-TEXT" not in str(raised.value)


def test_another_http_400_is_not_a_refusal() -> None:
    recorder = Recorder(error(400, "invalid_request_error"))
    with pytest.raises(Exception) as raised:  # noqa: PT011 - the point is what it is not
        make_provider(recorder).complete(MESSAGES)
    assert not isinstance(raised.value, GuardrailRefusal | ProviderUnavailable)


def test_a_filtered_embedding_input_is_a_refusal() -> None:
    recorder = Recorder(error(400, "content_filter"))
    with pytest.raises(GuardrailRefusal):
        make_provider(recorder).embed(["a question"])


# --- retry: once on 429 and 5xx, then unavailable ------------------------------------------


@pytest.mark.parametrize("status", [429, 500, 503])
def test_one_retry_then_success(status: int) -> None:
    recorder = Recorder(error(status, str(status), **NO_SLEEP), completion())
    result = make_provider(recorder).complete(MESSAGES)
    assert result.content == "You get 18 days [1]."
    assert len(recorder.requests) == 2


@pytest.mark.parametrize("status", [429, 500, 503])
def test_two_failures_are_provider_unavailable(status: int) -> None:
    recorder = Recorder(error(status, str(status), **NO_SLEEP))
    with pytest.raises(ProviderUnavailable) as raised:
        make_provider(recorder).complete(MESSAGES)
    assert len(recorder.requests) == 2  # the call and exactly one retry
    assert raised.value.status == status


def test_a_connection_error_is_provider_unavailable() -> None:
    def refuse(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("connection refused", request=request)

    with pytest.raises(ProviderUnavailable):
        make_provider(refuse).complete(MESSAGES)


def test_a_failed_token_fetch_is_provider_unavailable() -> None:
    from azure.core.exceptions import ClientAuthenticationError

    def no_token() -> str:
        raise ClientAuthenticationError("no managed identity endpoint")

    recorder = Recorder(completion())
    with pytest.raises(ProviderUnavailable):
        make_provider(recorder, token_provider=no_token).complete(MESSAGES)
    assert recorder.requests == []


def test_embedding_failures_are_provider_unavailable() -> None:
    recorder = Recorder(error(503, "503", **NO_SLEEP))
    with pytest.raises(ProviderUnavailable):
        make_provider(recorder).embed(["a question"])
    assert len(recorder.requests) == 2


# --- reachable(): what /healthz asks --------------------------------------------------------


def test_reachable_fetches_a_token_and_calls_no_model() -> None:
    recorder = Recorder(completion())
    assert make_provider(recorder).reachable() is True
    assert recorder.requests == []


def test_not_reachable_when_the_token_fetch_fails() -> None:
    from azure.identity import CredentialUnavailableError

    def no_token() -> str:
        raise CredentialUnavailableError("az login needed")

    assert make_provider(Recorder(completion()), token_provider=no_token).reachable() is False


# --- tools ---------------------------------------------------------------------------------

TOOL = {
    "type": "function",
    "function": {
        "name": "get_leave_balance",
        "description": "Leave balance of the caller.",
        "parameters": {"type": "object", "properties": {"leave_type": {"type": "string"}}},
    },
}


def tool_call(arguments: str) -> dict[str, Any]:
    return {
        "id": "call_1",
        "type": "function",
        "function": {"name": "get_leave_balance", "arguments": arguments},
    }


def test_tools_are_sent_and_tool_calls_are_parsed() -> None:
    calls = [tool_call('{"leave_type": "vacation"}')]
    recorder = Recorder(completion(None, finish_reason="tool_calls", tool_calls=calls))
    result = make_provider(recorder).complete(MESSAGES, tools=[TOOL])
    assert recorder.body()["tools"] == [TOOL]
    assert result.content is None
    assert result.finish_reason == "tool_calls"
    assert result.tool_calls == (
        ToolCall(id="call_1", name="get_leave_balance", arguments={"leave_type": "vacation"}),
    )


def test_tools_are_left_out_when_none_are_offered() -> None:
    recorder = Recorder(completion())
    make_provider(recorder).complete(MESSAGES)
    assert "tools" not in recorder.body()


@pytest.mark.parametrize("arguments", ["{not json", '["a list"]', ""])
def test_unparsable_tool_arguments_become_an_empty_mapping(arguments: str) -> None:
    recorder = Recorder(
        completion(None, finish_reason="tool_calls", tool_calls=[tool_call(arguments)])
    )
    result = make_provider(recorder).complete(MESSAGES, tools=[TOOL])
    assert result.tool_calls[0].arguments == {}


# --- embeddings ----------------------------------------------------------------------------


def test_embed_returns_normalized_float32_rows_in_input_order() -> None:
    recorder = Recorder(embeddings([3.0, 0.0, 4.0, 0.0], [0.0, 2.0, 0.0, 0.0], reverse=True))
    out = make_provider(recorder).embed(["first", "second"])
    assert recorder.body() == {"model": "embed", "input": ["first", "second"], **_extra(recorder)}
    assert str(recorder.requests[0].url) == f"{ENDPOINT}embeddings"
    assert out.dtype == np.float32
    assert out.shape == (2, DIMENSION)
    np.testing.assert_allclose(out[0], [0.6, 0.0, 0.8, 0.0], rtol=1e-6)
    np.testing.assert_allclose(out[1], [0.0, 1.0, 0.0, 0.0], rtol=1e-6)


def _extra(recorder: Recorder) -> dict[str, Any]:
    """Whatever the SDK adds to an embeddings request besides `model` and `input`."""
    return {k: v for k, v in recorder.body().items() if k not in {"model", "input"}}


def test_embed_asks_for_float_vectors() -> None:
    recorder = Recorder(embeddings([1.0, 0.0, 0.0, 0.0]))
    make_provider(recorder).embed(["one"])
    assert recorder.body()["encoding_format"] == "float"


def test_embed_of_nothing_makes_no_call() -> None:
    recorder = Recorder(embeddings())
    out = make_provider(recorder).embed([])
    assert out.shape == (0, DIMENSION)
    assert out.dtype == np.float32
    assert recorder.requests == []


def test_embed_splits_large_inputs_into_batches() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        texts = json.loads(request.content)["input"]
        return embeddings(*[[float(len(text)), 0.0, 0.0, 1.0] for text in texts])

    counted = Recorder()
    counted.responses = []

    def counting(request: httpx2.Request) -> httpx2.Response:
        counted.requests.append(request)
        return handler(request)

    texts = ["x" * (i % 7 + 1) for i in range(5)]
    out = make_provider(counting, embed_batch_size=2).embed(texts)
    assert [len(json.loads(r.content)["input"]) for r in counted.requests] == [2, 2, 1]
    assert out.shape == (5, DIMENSION)
    # each row is still the row of its own text
    expected = np.array([[len(t), 0.0, 0.0, 1.0] for t in texts], dtype=np.float32)
    expected /= np.linalg.norm(expected, axis=1, keepdims=True)
    np.testing.assert_allclose(out, expected, rtol=1e-6)


def test_a_vector_of_another_dimension_fails_loudly() -> None:
    recorder = Recorder(embeddings([1.0, 0.0, 0.0]))
    with pytest.raises(ValueError, match="dimension"):
        make_provider(recorder).embed(["one"])


def test_a_missing_vector_fails_loudly() -> None:
    recorder = Recorder(embeddings([1.0, 0.0, 0.0, 0.0]))
    with pytest.raises(ValueError, match="1 embedding"):
        make_provider(recorder).embed(["one", "two"])


# --- credentials and get_provider ----------------------------------------------------------


class FakeCredential:
    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs


def patch_identity(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Replace the azure-identity entry points and record how they are called."""
    import hrbot.providers.azure_openai as module

    seen: dict[str, Any] = {}

    def managed(**kwargs: Any) -> FakeCredential:
        seen["kind"] = "managed"
        return FakeCredential(**kwargs)

    def default(**kwargs: Any) -> FakeCredential:
        seen["kind"] = "default"
        return FakeCredential(**kwargs)

    def bearer(credential: FakeCredential, *scopes: str) -> Callable[[], str]:
        seen["credential"] = credential
        seen["scopes"] = scopes
        return lambda: "identity-token"

    monkeypatch.setattr(module, "ManagedIdentityCredential", managed)
    monkeypatch.setattr(module, "DefaultAzureCredential", default)
    monkeypatch.setattr(module, "get_bearer_token_provider", bearer)
    return seen


def test_a_client_id_selects_the_managed_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = patch_identity(monkeypatch)
    recorder = Recorder(completion())
    provider = AzureOpenAIProvider(
        endpoint=ENDPOINT,
        chat_deployment="chat",
        embed_deployment="embed",
        client_id="00000000-0000-0000-0000-000000000001",
        http_client=httpx2.Client(transport=httpx2.MockTransport(recorder)),
    )
    provider.complete(MESSAGES)
    assert seen["kind"] == "managed"
    assert seen["credential"].kwargs == {"client_id": "00000000-0000-0000-0000-000000000001"}
    assert seen["scopes"] == (TOKEN_SCOPE,) == ("https://ai.azure.com/.default",)
    assert recorder.requests[0].headers["authorization"] == "Bearer identity-token"


def test_no_client_id_selects_the_default_credential(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = patch_identity(monkeypatch)
    AzureOpenAIProvider(endpoint=ENDPOINT, chat_deployment="chat", embed_deployment="embed")
    assert seen["kind"] == "default"


def test_get_provider_builds_the_azure_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    patch_identity(monkeypatch)
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        provider="azure",
        azure_openai_endpoint=ENDPOINT,
        azure_openai_chat_deployment="chat-x",
        azure_openai_embed_deployment="embed-x",
    )
    provider = get_provider(settings)
    assert isinstance(provider, AzureOpenAIProvider)
    assert provider.provider_id == "azure"
    assert provider.chat_model == "chat-x"
    assert provider.embedding_model == "embed-x"
    assert provider.dimension == 1536


def test_get_provider_needs_an_endpoint() -> None:
    settings = Settings(_env_file=None, provider="azure")  # type: ignore[call-arg]
    with pytest.raises(ValueError, match="AZURE_OPENAI_ENDPOINT"):
        get_provider(settings)


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://llmlab.openai.azure.com",
        "https://llmlab.openai.azure.com/",
        "https://llmlab.openai.azure.com/openai/v1/openai/v1/",
        "https://llmlab.openai.azure.com/openai/deployments/chat",
    ],
)
def test_an_endpoint_that_is_not_the_v1_base_url_is_refused(endpoint: str) -> None:
    """The first Azure deploy sent requests to .../openai/v1/openai/v1/embeddings (404)."""
    with pytest.raises(ValueError, match="/openai/v1/"):
        AzureOpenAIProvider(endpoint=endpoint, chat_deployment="chat", embed_deployment="embed")


@pytest.mark.parametrize(
    "endpoint", ["http://llmlab.openai.azure.com/openai/v1/", "llmlab.openai.azure.com/openai/v1/"]
)
def test_a_plain_http_endpoint_is_refused(endpoint: str) -> None:
    with pytest.raises(ValueError, match="https"):
        AzureOpenAIProvider(
            endpoint=endpoint,
            chat_deployment="chat",
            embed_deployment="embed",
            token_provider=lambda: "fake-token",
        )
