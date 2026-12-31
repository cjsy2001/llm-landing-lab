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
  CHECKING: "Checking that you are signed in.",
  REDIRECTING: "Going to the sign-in page.",
  SIGN_IN: "You are not signed in. Sign in to ask a question.",
  SESSION_FORBIDDEN: "This account may not use the assistant.",
  SESSION_FAILED: "The assistant could not be reached. Reload the page to try again.",
});

const MAX_QUESTION = 2000;
const ASK_URL = "/v1/ask";
const SESSION_URL = "/v1/session";
// Fixed addresses of the platform's built-in authentication, never a value from a response.
const LOGIN_URL = "/.auth/login/aad?post_login_redirect_uri=/";
// On the 204 of the session route when the platform is in front of the app (the Azure
// deployment). A local run has no sign-in and so nothing to sign out of.
const AUTH_HEADER = "X-HRBot-Auth";
// A flag in sessionStorage, never a token: this tab has already been sent to sign-in once, so
// a second 401 shows a link instead of redirecting again.
const SIGNIN_MARKER = "hrbot.signin";

const form = document.getElementById("ask-form");
const questionBox = document.getElementById("question");
const counter = document.getElementById("counter");
const sendButton = document.getElementById("send");
const conversation = document.getElementById("conversation");
const statusLine = document.getElementById("status");
const signInLine = document.getElementById("sign-in-line");
const signOutLink = document.getElementById("sign-out");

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

function setFormEnabled(enabled) {
  questionBox.disabled = !enabled;
  sendButton.disabled = !enabled;
}

function markerIsSet() {
  return sessionStorage.getItem(SIGNIN_MARKER) !== null;
}

// Not signed in and no automatic redirect left: a message and a link the user follows.
function offerSignIn() {
  setFormEnabled(false);
  signOutLink.hidden = true;
  signInLine.hidden = false;
  setStatus(MESSAGES.SIGN_IN);
}

// Ask the app whether the caller is signed in (plan.md, Sign-in flow, step 2).
async function checkSession() {
  setStatus(MESSAGES.CHECKING);
  let response;
  try {
    response = await fetch(SESSION_URL, { credentials: "same-origin" });
  } catch (error) {
    setStatus(MESSAGES.SESSION_FAILED);
    return;
  }
  if (response.status === 204) {
    signInLine.hidden = true;
    signOutLink.hidden = response.headers.get(AUTH_HEADER) !== "platform";
    setFormEnabled(true);
    setStatus("");
    questionBox.focus();
  } else if (response.status === 401) {
    if (markerIsSet()) {
      offerSignIn();
    } else {
      sessionStorage.setItem(SIGNIN_MARKER, "1");
      setStatus(MESSAGES.REDIRECTING);
      window.location.assign(LOGIN_URL);
    }
  } else if (response.status === 403) {
    setStatus(MESSAGES.SESSION_FORBIDDEN);
  } else {
    setStatus(MESSAGES.SESSION_FAILED);
  }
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
    // The platform's sign-in layer refuses a cookie POST from a browser without a Referer (D-051).
    referrerPolicy: "same-origin",
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const error = new Error("status " + response.status);
    error.status = response.status;
    throw error;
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
    if (error.status === 401) {
      // The session ended. The question stays in the box for after the sign-in.
      sessionStorage.removeItem(SIGNIN_MARKER);
      offerSignIn();
      return;
    }
    setStatus(MESSAGES.FAILED);
  }
  setBusy(false);
  questionBox.focus();
}

form.addEventListener("submit", onSubmit);
questionBox.addEventListener("input", updateCounter);
updateCounter();
checkSession();
