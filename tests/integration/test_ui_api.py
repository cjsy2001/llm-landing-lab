"""What the page needs from the API: the session route and the cross-site controls.

FR-017 (`GET /v1/session`, D-044) and FR-018 (the `Sec-Fetch-Site` allow-list, the JSON content
type, no CORS; D-049, research.md R-05). The existing callers send no `Sec-Fetch-Site` header and
must see no change (FR-004, NFR-004).
"""

import base64
import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hrbot.api.app import create_app
from hrbot.api.principal import OBJECT_ID_CLAIMS, PRINCIPAL_HEADER
from hrbot.config import Settings

CANONICAL = "How many days of parental leave do I get?"
OBJECT_ID = "00000000-0000-0000-0000-0000000000a1"
AUTH_HEADER = "x-hrbot-auth"


def principal_header(object_id: str = OBJECT_ID) -> dict[str, str]:
    document = {"auth_typ": "aad", "claims": [{"typ": OBJECT_ID_CLAIMS[0], "val": object_id}]}
    return {PRINCIPAL_HEADER: base64.b64encode(json.dumps(document).encode()).decode()}


@pytest.fixture
def client(corpus_index: Path) -> Iterator[TestClient]:
    with TestClient(create_app(Settings(index_path=corpus_index))) as test_client:
        yield test_client


@pytest.fixture
def azure_client(corpus_index: Path) -> Iterator[TestClient]:
    settings = Settings(env="azure", provider="stub", index_path=corpus_index)
    with TestClient(create_app(settings)) as test_client:
        yield test_client


# --- GET /v1/session (FR-017) -----------------------------------------------------------


def test_session_is_204_locally_without_the_platform_header(client: TestClient) -> None:
    response = client.get("/v1/session")
    assert response.status_code == 204
    assert response.content == b""
    assert AUTH_HEADER not in response.headers


def test_session_is_401_in_azure_without_a_principal(azure_client: TestClient) -> None:
    response = azure_client.get("/v1/session")
    assert response.status_code == 401
    assert AUTH_HEADER not in response.headers


def test_session_is_401_in_azure_with_an_unusable_principal(azure_client: TestClient) -> None:
    response = azure_client.get("/v1/session", headers={PRINCIPAL_HEADER: "not-base64!"})
    assert response.status_code == 401


def test_session_is_204_in_azure_with_a_principal(azure_client: TestClient) -> None:
    response = azure_client.get("/v1/session", headers=principal_header())
    assert response.status_code == 204
    assert response.content == b""
    assert response.headers[AUTH_HEADER] == "platform"


def test_session_returns_nothing_about_the_caller(azure_client: TestClient) -> None:
    response = azure_client.get("/v1/session", headers=principal_header())
    dump = json.dumps(dict(response.headers)) + response.text
    assert OBJECT_ID not in dump
    assert "set-cookie" not in response.headers


# --- the Sec-Fetch-Site allow-list on POST /v1/ask (FR-018) -------------------------------


@pytest.mark.parametrize("site", ["cross-site", "same-site", "bogus", ""])
def test_ask_refuses_a_request_from_another_site(client: TestClient, site: str) -> None:
    response = client.post(
        "/v1/ask", json={"question": CANONICAL}, headers={"Sec-Fetch-Site": site}
    )
    assert response.status_code == 403
    assert "answer" not in response.text
    assert response.headers["x-request-id"]


@pytest.mark.parametrize("site", ["cross-site", "same-site"])
def test_the_refusal_comes_before_the_principal_is_read(
    azure_client: TestClient, site: str
) -> None:
    # Without the check this request is a 401: no principal header in an Azure app.
    response = azure_client.post(
        "/v1/ask", json={"question": CANONICAL}, headers={"Sec-Fetch-Site": site}
    )
    assert response.status_code == 403


def test_the_refusal_comes_before_the_body_is_validated(client: TestClient) -> None:
    # Second analysis G-05: plan.md says "before anything else", so also before the 422.
    response = client.post(
        "/v1/ask",
        content="question=x",
        headers={"Sec-Fetch-Site": "cross-site", "Content-Type": "text/plain"},
    )
    assert response.status_code == 403


@pytest.mark.parametrize(
    "headers", [{"Sec-Fetch-Site": "same-origin"}, {"Sec-Fetch-Site": "none"}, {}]
)
def test_ask_answers_same_origin_and_headerless_callers(
    client: TestClient, headers: dict[str, str]
) -> None:
    response = client.post("/v1/ask", json={"question": CANONICAL}, headers=headers)
    assert response.status_code == 200
    assert len(response.json()["citations"]) >= 1


def test_other_routes_have_no_fetch_site_check(client: TestClient) -> None:
    headers = {"Sec-Fetch-Site": "cross-site"}
    assert client.get("/healthz", headers=headers).status_code == 200
    assert client.get("/v1/session", headers=headers).status_code == 204
    assert client.get("/", headers=headers).status_code == 200


# --- JSON content type and no CORS (FR-018) -----------------------------------------------


@pytest.mark.parametrize(
    "content_type", ["text/plain", "application/x-www-form-urlencoded", "multipart/form-data"]
)
def test_a_json_body_with_another_content_type_is_not_accepted(
    client: TestClient, content_type: str
) -> None:
    # Pins FastAPI's strict content type: these are the types a cross-site form can send.
    response = client.post(
        "/v1/ask",
        content=json.dumps({"question": CANONICAL}),
        headers={"Content-Type": content_type},
    )
    assert response.status_code == 422


def test_no_response_carries_a_cors_header(client: TestClient) -> None:
    origin = {"Origin": "https://elsewhere.example"}
    responses = [
        client.get("/", headers=origin),
        client.get("/ui/app.js", headers=origin),
        client.get("/healthz", headers=origin),
        client.get("/v1/session", headers=origin),
        client.post("/v1/ask", json={"question": CANONICAL}, headers=origin),
        client.options(
            "/v1/ask",
            headers={
                **origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        ),
    ]
    for response in responses:
        cors = [name for name in response.headers if name.lower().startswith("access-control-")]
        assert cors == []
    assert responses[-1].status_code == 405
