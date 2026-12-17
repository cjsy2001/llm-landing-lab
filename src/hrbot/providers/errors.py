"""What a provider raises instead of an answer. The pipeline and the API map both to a response."""

from typing import Literal

FilterCode = Literal["content_filter", "content_filter_error"]


class ProviderError(Exception):
    """Any failure of a provider that the callers handle; the command line prints it."""


class ProviderConfigError(ProviderError, ValueError):
    """The settings do not describe a usable provider (for example, no endpoint)."""


class GuardrailRefusal(ProviderError):  # noqa: N818 - the name is the plan's (§ Provider interface)
    """The platform content filter blocked the call, or could not run (research.md R-09).

    `code` is the `refusal_code` of the response. The message never holds model or user text.
    """

    def __init__(self, code: FilterCode) -> None:
        super().__init__(f"refused by the content filter: {code}")
        self.code: FilterCode = code


class ProviderUnavailable(ProviderError):  # noqa: N818 - reads as a state, like the HTTP 503 it becomes
    """The provider could not be reached or kept failing after one retry. The API answers 503.

    `status` is the last HTTP status, or None when no response arrived (network, token).
    """

    def __init__(self, reason: str, *, status: int | None = None) -> None:
        super().__init__(reason)
        self.status = status
