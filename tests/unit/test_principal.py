"""resolve_principal: the caller's identity from X-MS-CLIENT-PRINCIPAL (L40, D-014)."""

import base64
import json

import pytest

from hrbot.api.principal import (
    OBJECT_ID_CLAIMS,
    PRINCIPAL_HEADER,
    Principal,
    Unauthenticated,
    resolve_principal,
)
from hrbot.config import Settings

A = "00000000-0000-0000-0000-0000000000a1"
B = "00000000-0000-0000-0000-0000000000b2"
LONG_CLAIM, SHORT_CLAIM = OBJECT_ID_CLAIMS


def encode_principal(claims: list[dict[str, str]]) -> str:
    """The header value Container Apps built-in auth sends: base64 of a JSON principal."""
    document = {
        "auth_typ": "aad",
        "claims": claims,
        "name_typ": "name",
        "role_typ": "roles",
    }
    return base64.b64encode(json.dumps(document).encode()).decode()


def b64(raw: str) -> str:
    return base64.b64encode(raw.encode()).decode()


@pytest.fixture
def local() -> Settings:
    return Settings(env="local")


@pytest.fixture
def azure() -> Settings:
    return Settings(env="azure", provider="stub")


def test_header_name_and_claim_types() -> None:
    assert PRINCIPAL_HEADER == "X-MS-CLIENT-PRINCIPAL"
    assert LONG_CLAIM == "http://schemas.microsoft.com/identity/claims/objectidentifier"
    assert SHORT_CLAIM == "oid"


def test_principal_is_a_frozen_value() -> None:
    assert Principal(A) == Principal(id=A)
    with pytest.raises(AttributeError):
        Principal(A).id = B  # type: ignore[misc]


# --- local: the header is ignored -------------------------------------------------------


def test_local_without_header_is_the_demo_principal(local: Settings) -> None:
    assert resolve_principal(None, local) == Principal(Settings().demo_principal_id)


def test_local_ignores_a_valid_header(local: Settings) -> None:
    header = encode_principal([{"typ": LONG_CLAIM, "val": A}])
    assert resolve_principal(header, local) == Principal(Settings().demo_principal_id)


@pytest.mark.parametrize("garbage", ["", "not base64 at all!!", b64("not json"), b64("[1]")])
def test_local_ignores_a_garbage_header(local: Settings, garbage: str) -> None:
    assert resolve_principal(garbage, local) == Principal(Settings().demo_principal_id)


def test_any_env_other_than_azure_is_local() -> None:
    settings = Settings(env="dev")
    header = encode_principal([{"typ": LONG_CLAIM, "val": A}])
    assert resolve_principal(header, settings) == Principal(settings.demo_principal_id)


# --- azure: the header is the only source -----------------------------------------------


def test_azure_reads_the_long_object_id_claim(azure: Settings) -> None:
    header = encode_principal([{"typ": LONG_CLAIM, "val": A}])
    assert resolve_principal(header, azure) == Principal(A)


def test_azure_reads_the_oid_claim(azure: Settings) -> None:
    header = encode_principal([{"typ": SHORT_CLAIM, "val": B}])
    assert resolve_principal(header, azure) == Principal(B)


def test_azure_skips_unrelated_claims_before_the_object_id(azure: Settings) -> None:
    header = encode_principal(
        [
            {"typ": "name", "val": "Some Person"},
            {
                "typ": "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier",
                "val": B,
            },
            {"typ": SHORT_CLAIM, "val": A},
        ]
    )
    assert resolve_principal(header, azure) == Principal(A)


def test_azure_takes_the_first_object_id_claim(azure: Settings) -> None:
    header = encode_principal(
        [{"typ": SHORT_CLAIM, "val": A}, {"typ": LONG_CLAIM, "val": B}],
    )
    assert resolve_principal(header, azure) == Principal(A)


def test_azure_never_uses_the_demo_principal(azure: Settings) -> None:
    header = encode_principal([{"typ": LONG_CLAIM, "val": A}])
    assert resolve_principal(header, azure).id != azure.demo_principal_id


BAD_HEADERS = {
    "missing": None,
    "empty": "",
    "not base64": "!!! this is not base64 !!!",
    "base64 of non-JSON": b64("this is not json"),
    "base64 of a JSON list": b64("[1, 2, 3]"),
    "base64 of a JSON string": b64('"just a string"'),
    "no claims key": b64(json.dumps({"auth_typ": "aad"})),
    "empty claims": encode_principal([]),
    "no object id claim": encode_principal([{"typ": "name", "val": "Some Person"}]),
    "empty object id": encode_principal([{"typ": LONG_CLAIM, "val": ""}]),
    "empty oid": encode_principal([{"typ": SHORT_CLAIM, "val": ""}]),
}


@pytest.mark.parametrize("header", list(BAD_HEADERS.values()), ids=list(BAD_HEADERS))
def test_azure_rejects_a_header_without_a_usable_object_id(
    azure: Settings, header: str | None
) -> None:
    with pytest.raises(Unauthenticated):
        resolve_principal(header, azure)


def test_unauthenticated_is_an_exception() -> None:
    assert issubclass(Unauthenticated, Exception)
