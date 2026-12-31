"""US1 Ask and read: one question, its answer and citations, shown as text (SC-001, SC-003)."""

import json
from typing import Any

import pytest
from playwright.sync_api import Page, Request, Route, expect

from tests.ui.conftest import AskRecorder
from tests.ui.messages import message

pytestmark = pytest.mark.ui

CANONICAL = "How many days of parental leave do I get?"
HOSTILE_SCRIPT = "<script>window.__x=1</script>"
HOSTILE_IMG = '<img src=x onerror="window.__x=1">'


def send(page: Page, question: str) -> None:
    page.locator("#question").fill(question)
    page.locator("#send").click()


def fulfill_json(route: Route, body: dict[str, Any], status: int = 200) -> None:
    route.fulfill(status=status, content_type="application/json", body=json.dumps(body))


def test_a_question_gets_its_answer_and_citations(page: Page, recorder: AskRecorder) -> None:
    page.goto("/")
    with page.expect_response("**/v1/ask") as caught:
        send(page, CANONICAL)
    body = caught.value.json()
    assert len(body["citations"]) >= 1

    turn = page.locator("#conversation .turn").last
    expect(turn.locator(".question")).to_have_text(CANONICAL)
    expect(turn.locator(".answer")).to_have_text(body["answer"])
    citations = turn.locator(".citations li")
    expect(citations).to_have_count(len(body["citations"]))
    first = body["citations"][0]
    expect(citations.first.locator(".document-id")).to_have_text(first["document_id"])
    expect(citations.first.locator(".snippet")).to_have_text(first["snippet"])


def test_the_request_has_exactly_the_documented_fields(page: Page, recorder: AskRecorder) -> None:
    page.goto("/")
    with page.expect_response("**/v1/ask"):
        send(page, CANONICAL)
    assert recorder.bodies == [{"question": CANONICAL, "mode": "rag", "debug": False}]


def test_the_request_carries_a_referer_to_its_own_origin(page: Page, base_url: str) -> None:
    """D-051: the platform refuses a cookie-authenticated POST from a browser without one."""
    page.goto("/")
    with page.expect_request("**/v1/ask") as caught:
        send(page, CANONICAL)
    assert caught.value.header_value("referer") == f"{base_url}/"


@pytest.mark.parametrize("question", ["", "   \n  "])
def test_an_empty_question_is_not_sent(page: Page, recorder: AskRecorder, question: str) -> None:
    page.goto("/")
    send(page, question)
    expect(page.locator("#status")).to_have_text(message("EMPTY"))
    assert recorder.bodies == []
    expect(page.locator("#conversation .turn")).to_have_count(0)


def test_a_question_of_2001_characters_is_not_sent(page: Page, recorder: AskRecorder) -> None:
    page.goto("/")
    # `maxlength` stops typing at 2000; a pasted or scripted value can still be longer.
    page.locator("#question").evaluate("(node, value) => { node.value = value; }", "x" * 2001)
    page.locator("#send").click()
    expect(page.locator("#status")).to_have_text(message("TOO_LONG"))
    assert "2000" in message("TOO_LONG")
    assert recorder.bodies == []


def test_a_question_of_2000_characters_is_sent(page: Page, recorder: AskRecorder) -> None:
    page.goto("/")
    assert page.locator("#question").get_attribute("maxlength") == "2000"
    with page.expect_response("**/v1/ask"):
        send(page, "x" * 2000)
    assert len(recorder.bodies) == 1


def test_hostile_text_from_the_api_is_shown_as_text(page: Page) -> None:
    dialogs: list[str] = []
    page.on("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.dismiss()))
    answer = f"Twenty days. {HOSTILE_SCRIPT} {HOSTILE_IMG}"
    snippet = f"Policy text {HOSTILE_IMG} {HOSTILE_SCRIPT}"
    document_id = f"leave/{HOSTILE_IMG}.md"
    page.route(
        "**/v1/ask",
        lambda route: fulfill_json(
            route,
            {
                "answer": answer,
                "citations": [{"document_id": document_id, "chunk_id": "c1", "snippet": snippet}],
                "conversation_id": "c-1",
                "refused": False,
                "refusal_code": None,
                "trace": None,
            },
        ),
    )
    page.goto("/")
    scripts_before = page.locator("script").count()
    send(page, CANONICAL)

    turn = page.locator("#conversation .turn").last
    expect(turn.locator(".answer")).to_have_text(answer)
    expect(turn.locator(".citations .snippet")).to_have_text(snippet)
    expect(turn.locator(".citations .document-id")).to_have_text(document_id)
    assert page.evaluate("typeof window.__x") == "undefined"
    assert page.locator("script").count() == scripts_before
    assert page.locator("img").count() == 0
    assert dialogs == []


def test_the_page_asks_nothing_of_another_origin(page: Page, base_url: str) -> None:
    requests: list[str] = []

    def remember(request: Request) -> None:
        requests.append(request.url)

    page.on("request", remember)
    page.goto("/")
    with page.expect_response("**/v1/ask"):
        send(page, CANONICAL)
    expect(page.locator("#conversation .turn .answer")).not_to_be_empty()
    assert requests
    assert [url for url in requests if not url.startswith(base_url + "/")] == []
