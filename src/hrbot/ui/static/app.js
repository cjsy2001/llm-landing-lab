"use strict";

// The Ask UI (spec 003). One page, no library, no token.
// Every value from the API is written with textContent on an element made with createElement;
// no value from the API becomes markup, an address or code (FR-011).

// The fixed messages. The tests and the chapter quote this one place.
const MESSAGES = Object.freeze({
  EMPTY: "Type a question before you send.",
  TOO_LONG: "The question is longer than 2000 characters. Shorten it and send again.",
  SENDING: "Sending the question.",
  FAILED: "The question could not be sent. Try again.",
});

const MAX_QUESTION = 2000;
const ASK_URL = "/v1/ask";

const form = document.getElementById("ask-form");
const questionBox = document.getElementById("question");
const counter = document.getElementById("counter");
const sendButton = document.getElementById("send");
const conversation = document.getElementById("conversation");
const statusLine = document.getElementById("status");

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) {
    node.className = className;
  }
  if (text !== undefined) {
    node.textContent = String(text);
  }
  return node;
}

function setStatus(text) {
  statusLine.textContent = text;
}

function updateCounter() {
  counter.textContent = questionBox.value.length + " of " + MAX_QUESTION + " characters";
}

function setBusy(busy) {
  sendButton.disabled = busy;
}

// Why the question cannot be sent, or "" when it can (FR-002).
function questionProblem(question) {
  if (question.trim() === "") {
    return MESSAGES.EMPTY;
  }
  if (question.length > MAX_QUESTION) {
    return MESSAGES.TOO_LONG;
  }
  return "";
}

function citationList(citations) {
  const list = element("ul", "citations");
  for (const citation of citations) {
    const item = element("li");
    item.append(
      element("span", "document-id", citation.document_id),
      element("span", "snippet", citation.snippet)
    );
    list.append(item);
  }
  return list;
}

function showTurn(question, response) {
  const turn = element("article", "turn");
  turn.append(element("p", "question", question), element("p", "answer", response.answer));
  const citations = Array.isArray(response.citations) ? response.citations : [];
  if (citations.length > 0) {
    turn.append(element("h2", "citations-title", "Sources"), citationList(citations));
  }
  conversation.append(turn);
}

async function ask(question) {
  const body = { question: question, mode: "rag", debug: false };
  const response = await fetch(ASK_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error("status " + response.status);
  }
  return response.json();
}

async function onSubmit(event) {
  event.preventDefault();
  const question = questionBox.value;
  const problem = questionProblem(question);
  if (problem) {
    setStatus(problem);
    questionBox.focus();
    return;
  }
  setBusy(true);
  setStatus(MESSAGES.SENDING);
  try {
    const response = await ask(question);
    showTurn(question, response);
    questionBox.value = "";
    updateCounter();
    setStatus("");
  } catch (error) {
    setStatus(MESSAGES.FAILED);
  } finally {
    setBusy(false);
    questionBox.focus();
  }
}

form.addEventListener("submit", onSubmit);
questionBox.addEventListener("input", updateCounter);
updateCounter();
