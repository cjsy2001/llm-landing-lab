"""Azure OpenAI behind the provider interface: keyless, and fail-closed on the content filter.

Client construction is research.md R-02: a managed identity in Azure (`AZURE_CLIENT_ID`), the
developer's own login locally, a bearer token for `https://ai.azure.com/.default`, and the v1
API at `<endpoint>/openai/v1/`. There is no API key anywhere.

Three content-filter outcomes become `GuardrailRefusal` (research.md R-09):

- HTTP 400 with `code: content_filter`: the prompt was blocked;
- `finish_reason == "content_filter"`: the completion was blocked;
- an `error` inside `content_filter_results`: the filter could not run and the service answered
  unfiltered. The service fails open there, so this module closes it.

A 429 or 5xx is retried once by the SDK; after that the call raises `ProviderUnavailable`.
"""

import json
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import httpx2
import numpy as np
import openai
from azure.core.exceptions import ClientAuthenticationError
from azure.identity import (
    DefaultAzureCredential,
    ManagedIdentityCredential,
    get_bearer_token_provider,
)

from hrbot.config import Settings
from hrbot.providers.base import ChatResult, Embeddings, Message, ToolCall, ToolSpec, Usage
from hrbot.providers.errors import GuardrailRefusal, ProviderConfigError, ProviderUnavailable

TOKEN_SCOPE = "https://ai.azure.com/.default"  # noqa: S105 - an OAuth scope, not a credential
# Assumption: text-embedding-3-small returns 1536 numbers per text when `dimensions` is not
# sent. research.md does not record the figure, so `embed` checks every response against it.
EMBEDDING_DIMENSION = 1536
# How many texts go into one embeddings request. A conservative choice, not a service limit.
EMBED_BATCH_SIZE = 64
MAX_RETRIES = 1  # T024: one retry on 429 and 5xx, then 503
TIMEOUT_SECONDS = 30.0

_FILTER_CODE = "content_filter"
_V1_BASE_URL = re.compile(r"https://[^/\s]+/openai/v1/?")


class AzureOpenAIProvider:
    """Chat and embeddings from one Azure OpenAI account, by deployment name."""

    provider_id = "azure"

    def __init__(
        self,
        *,
        endpoint: str,
        chat_deployment: str,
        embed_deployment: str,
        client_id: str | None = None,
        dimension: int = EMBEDDING_DIMENSION,
        embed_batch_size: int = EMBED_BATCH_SIZE,
        token_provider: Callable[[], str] | None = None,
        http_client: httpx2.Client | None = None,
    ) -> None:
        """`token_provider` and `http_client` exist for tests; production passes neither."""
        if not endpoint.startswith("https://"):
            raise ProviderConfigError(
                f"AZURE_OPENAI_ENDPOINT must be an https URL, got {endpoint!r}"
            )
        # The setting is the v1 base URL, exactly as Terraform and .env.example write it. It is
        # used as given: appending the path again sent every call to a URL that answers 404.
        if not _V1_BASE_URL.fullmatch(endpoint):
            raise ProviderConfigError(
                "AZURE_OPENAI_ENDPOINT must be the v1 base URL "
                f"(https://<name>.openai.azure.com/openai/v1/), got {endpoint!r}"
            )
        if embed_batch_size < 1:
            raise ValueError("embed_batch_size must be at least 1")
        self.chat_model = chat_deployment
        self.embedding_model = embed_deployment
        self.dimension = dimension
        self._batch_size = embed_batch_size
        self._token_provider = token_provider or _identity_token_provider(client_id)
        self._client = openai.OpenAI(
            base_url=endpoint.rstrip("/") + "/",
            api_key=self._token,
            max_retries=MAX_RETRIES,
            timeout=TIMEOUT_SECONDS,
            http_client=http_client,
        )

    @classmethod
    def from_settings(cls, settings: Settings) -> "AzureOpenAIProvider":
        """The provider the runtime settings describe."""
        if settings.azure_openai_endpoint is None:
            raise ProviderConfigError("PROVIDER=azure needs AZURE_OPENAI_ENDPOINT")
        return cls(
            endpoint=settings.azure_openai_endpoint,
            chat_deployment=settings.azure_openai_chat_deployment,
            embed_deployment=settings.azure_openai_embed_deployment,
            client_id=settings.azure_client_id,
        )

    # --- token ---------------------------------------------------------------------------

    def _token(self) -> str:
        """A bearer token for the next request. azure-identity caches and refreshes it."""
        try:
            return self._token_provider()
        except ClientAuthenticationError as error:
            # Only the class name: the message can name tenant and identity details.
            raise ProviderUnavailable(f"no Azure token: {type(error).__name__}") from error

    def reachable(self) -> bool:
        """Whether a token can be had. `/healthz` asks this; no model is called."""
        try:
            self._token()
        except ProviderUnavailable:
            return False
        return True

    # --- chat ----------------------------------------------------------------------------

    def complete(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] | None = None,
        temperature: float | None = None,
    ) -> ChatResult:
        """One chat call. A filtered or unfiltered-by-accident answer raises `GuardrailRefusal`."""
        request: dict[str, Any] = {"model": self.chat_model, "messages": list(messages)}
        if tools:
            request["tools"] = list(tools)
        if temperature is not None:
            request["temperature"] = temperature
        response = self._call(lambda: self._client.chat.completions.create(**request))
        body = response.to_dict()
        choices = body.get("choices") or []
        if not choices:
            raise ProviderUnavailable("the chat response has no choices")
        choice = choices[0]
        if choice.get("finish_reason") == _FILTER_CODE:
            raise GuardrailRefusal("content_filter")
        if _filter_did_not_run(body):
            raise GuardrailRefusal("content_filter_error")
        message = choice.get("message") or {}
        usage = body.get("usage") or {}
        return ChatResult(
            content=message.get("content"),
            model=str(body.get("model") or self.chat_model),
            tool_calls=tuple(_tool_call(call) for call in message.get("tool_calls") or ()),
            usage=Usage(
                prompt_tokens=int(usage.get("prompt_tokens") or 0),
                completion_tokens=int(usage.get("completion_tokens") or 0),
            ),
            finish_reason=str(choice.get("finish_reason") or "stop"),
        )

    # --- embeddings ----------------------------------------------------------------------

    def embed(self, texts: Sequence[str]) -> Embeddings:
        """One L2-normalized row per text, in input order."""
        rows: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = list(texts[start : start + self._batch_size])
            rows.extend(self._embed_batch(batch))
        if not rows:
            return np.zeros((0, self.dimension), dtype=np.float32)
        matrix = np.asarray(rows, dtype=np.float32)
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0.0] = 1.0
        normalized: Embeddings = (matrix / norms).astype(np.float32)
        return normalized

    def _embed_batch(self, batch: list[str]) -> list[list[float]]:
        response = self._call(
            lambda: self._client.embeddings.create(
                model=self.embedding_model, input=batch, encoding_format="float"
            )
        )
        data = sorted(response.data, key=lambda item: item.index)
        if len(data) != len(batch):
            raise ValueError(f"asked for {len(batch)} embeddings, got {len(data)} embedding(s)")
        vectors = [list(item.embedding) for item in data]
        for vector in vectors:
            if len(vector) != self.dimension:
                raise ValueError(
                    f"embedding has {len(vector)} numbers, expected dimension {self.dimension}"
                )
        return vectors

    # --- errors --------------------------------------------------------------------------

    def _call[T](self, send: Callable[[], T]) -> T:
        """Run one SDK call and turn its failures into the two errors the app handles."""
        try:
            return send()
        except openai.BadRequestError as error:
            if error.code == _FILTER_CODE:
                raise GuardrailRefusal("content_filter") from error
            raise
        except openai.APIStatusError as error:
            status = error.status_code
            if status == 429 or status >= 500:
                raise ProviderUnavailable(
                    f"Azure OpenAI answered {status} after one retry", status=status
                ) from error
            raise
        except openai.APIConnectionError as error:  # includes timeouts
            cause = error.__cause__
            if isinstance(cause, ProviderUnavailable):
                raise cause from error
            raise ProviderUnavailable("Azure OpenAI could not be reached") from error


def _identity_token_provider(client_id: str | None) -> Callable[[], str]:
    """research.md R-02: the app's managed identity in Azure, the developer's login locally."""
    credential = (
        ManagedIdentityCredential(client_id=client_id) if client_id else DefaultAzureCredential()
    )
    provider: Callable[[], str] = get_bearer_token_provider(credential, TOKEN_SCOPE)
    return provider


def _filter_did_not_run(body: Mapping[str, Any]) -> bool:
    """True when any `content_filter_results` of the response reports an error.

    The documented code is `content_filter_error`; any other error object is read the same way,
    because it also means that part of the exchange was not filtered.
    """
    results = [choice.get("content_filter_results") for choice in body.get("choices") or ()]
    results += [
        prompt.get("content_filter_results") for prompt in body.get("prompt_filter_results") or ()
    ]
    return any(isinstance(result, Mapping) and result.get("error") for result in results)


def _tool_call(call: Mapping[str, Any]) -> ToolCall:
    """A tool call of the response. Arguments that are not a JSON object become `{}`.

    The tool's own argument check then rejects the call and the model sees that error.
    """
    function = call.get("function") or {}
    try:
        arguments = json.loads(function.get("arguments") or "")
    except json.JSONDecodeError:
        arguments = {}
    if not isinstance(arguments, dict):
        arguments = {}
    return ToolCall(id=str(call.get("id")), name=str(function.get("name")), arguments=arguments)
