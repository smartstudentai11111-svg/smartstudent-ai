// AI assistant: a ChatGPT-style conversation, optionally grounded in the
// student's own documents. The whole visible conversation is sent with every
// turn, so follow-up questions ("and when is it due?") work without repeating
// the subject.

import { api } from "../api.js?v=20261211";
import * as ui from "../ui.js?v=20261211";
import { t } from "../i18n.js?v=20261211";
import { openDocumentView } from "./documents.js?v=20261204";

const state = {
  messages: [], // { role: "user" | "assistant", content, mode?, model?, sources?, error?, notes? }
  pending: false,
  pendingQuestion: "",
  useDocuments: true,
  chatConfig: null,
};

export function setAssistantQuestion(question) {
  state.pendingQuestion = (question || "").trim();
}

function formatMessage(text) {
  const escaped = ui.escapeHtml(text);
  const withCode = escaped.replace(/`([^`\n]+)`/g, "<code>$1</code>");
  const withBold = withCode
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\[(D\d{3}|T\d{3})\]/g, '<span class="cite">[$1]</span>');
  return withBold
    .split(/\n{2,}/)
    .map((block) => `<p>${block.replace(/\n/g, "<br />")}</p>`)
    .join("");
}

function modeBadge(message) {
  if (message.error) return `<span class="badge red">${t("Model unavailable")}</span>`;
  if (message.mode === "llm") {
    return `<span class="badge green">${ui.escapeHtml(message.model || "chat")}</span>`;
  }
  if (message.mode === "local") {
    return `<span class="badge green">${t("Local model")} · ${ui.escapeHtml((message.model || "").split("/").pop())}</span>`;
  }
  if (message.mode === "extractive_fallback") {
    return `<span class="badge amber">${t("Documents only (fallback)")}</span>`;
  }
  return `<span class="badge amber">${t("Documents only")}</span>`;
}

function messageHtml(message) {
  if (message.role === "user") {
    return `<div class="chat-msg user">
        <div class="avatar" aria-hidden="true">You</div>
        <div class="bubble">${formatMessage(message.content)}</div>
      </div>`;
  }

  const sources = (message.sources || [])
    .map(
      (source) =>
        `<button class="citation" data-doc="${ui.escapeHtml(source.doc_id)}">
           <span class="badge accent">${ui.escapeHtml(source.doc_id)}</span>
           ${ui.escapeHtml(source.title)}
         </button>`
    )
    .join("");
  const notes = (message.notes || []).length
    ? `<div class="chat-notes">${message.notes.map((note) => ui.escapeHtml(note)).join("<br />")}</div>`
    : "";
  const error = message.error
    ? `<div class="chat-error">${ui.escapeHtml(message.error)}</div>`
    : "";

  return `<div class="chat-msg bot">
      <div class="avatar" aria-hidden="true">AI</div>
      <div class="bubble">
        ${modeBadge(message)}
        <div class="bubble-text">${formatMessage(message.content)}</div>
        ${error}
        ${notes}
        ${sources ? `<div class="chat-sources"><span class="small muted">${t("From your documents")}</span>${sources}</div>` : ""}
      </div>
    </div>`;
}

function renderSetup(host) {
  if (!host) return;
  const config = state.chatConfig;
  if (!config || config.configured) {
    host.innerHTML = "";
    return;
  }
  if (config.local?.available && !config.local?.error) {
    const model = (config.local.model || "").split("/").pop();
    const loading = !config.local.loaded;
    host.innerHTML = `<div class="notice info" style="margin-bottom:14px">
        <strong>${t("Offline model on this computer")}</strong>
        ${ui.escapeHtml(model)} · ${t("no API key needed")} ·
        ${loading ? t("still loading, the first reply may take longer") : t("replies may take 10-20 seconds on CPU")}
      </div>`;
    return;
  }
  host.innerHTML = `<div class="notice info" style="margin-bottom:14px">
      <strong>${t("Chat model not connected yet.")}</strong>
      ${t("The assistant is answering by quoting your documents. For ChatGPT-style replies, put an API key in")}
      <code>smartstudent-ai/.env</code> ${t("and restart the server:")}
      <div class="mono small" style="margin-top:8px;line-height:1.7">
        LLM_API_KEY=your-key<br />
        # optional: LLM_BASE_URL=https://freebuff.com/api/v1/paid<br />
        # optional: LLM_MODEL=gpt-4o-mini
      </div>
      <div class="small" style="margin-top:8px">
        ${t("Any OpenAI-compatible provider works (Freebuff, OpenAI, Groq, Ollama). Get a Freebuff key from Account → Developer API.")}
      </div>
    </div>`;
}

function renderLog(host) {
  if (!host) return;
  const typing = state.pending
    ? `<div class="chat-msg bot">
         <div class="avatar" aria-hidden="true">AI</div>
         <div class="bubble"><span class="typing"><span></span><span></span><span></span></span></div>
       </div>`
    : "";

  const empty = state.messages.length
    ? ""
    : `<div class="chat-empty">
         <h2>${t("Ask me anything about your studies")}</h2>
         <p class="card-sub">${t("Deadlines, exam coverage, project requirements, or explaining a concept - I keep the conversation in mind.")}</p>
         <div class="row">
           ${[
             "What should I study before my statistics exam?",
             "When is the CS301 midterm and what does it cover?",
             "Explain normalization in databases with an example.",
             "Plan my week around the nearest deadlines.",
           ]
             .map(
               (question) =>
                 `<button class="btn small" data-suggest="${ui.escapeHtml(question)}">${ui.escapeHtml(t(question))}</button>`
             )
             .join("")}
         </div>
       </div>`;

  host.innerHTML = empty + state.messages.map(messageHtml).join("") + typing;
  host.querySelectorAll("[data-doc]").forEach((button) => {
    button.addEventListener("click", () => openDocumentView(button.dataset.doc));
  });
  host.querySelectorAll("[data-suggest]").forEach((button) => {
    button.addEventListener("click", () => send(button.dataset.suggest));
  });
  const status = document.getElementById("chat-status");
  if (status) {
    const asked = state.messages.filter((message) => message.role === "user").length;
    status.textContent = state.pending
      ? t("Thinking...")
      : t("{n} questions in this chat", { n: asked });
  }
  host.scrollTop = host.scrollHeight;
}

async function send(question) {
  const input = document.getElementById("chat-input");
  const text = (question ?? input?.value ?? "").trim();
  if (!text || state.pending) return;

  state.messages.push({ role: "user", content: text });
  state.pending = true;
  if (input) {
    input.value = "";
    input.style.height = "";
  }
  const log = document.getElementById("chat-log");
  const button = document.getElementById("chat-send");
  renderLog(log);
  if (button) button.disabled = true;

  try {
    const data = await api.chat({
      messages: state.messages.map(({ role, content }) => ({ role, content })),
      use_documents: state.useDocuments,
    });
    state.messages.push({
      role: "assistant",
      content: data.answer,
      mode: data.mode,
      model: data.model,
      error: data.error,
      notes: data.notes,
      sources: data.sources,
    });
    if (data.provider) {
      state.chatConfig = data.provider;
      renderSetup(document.getElementById("chat-setup"));
    }
  } catch (error) {
    state.messages.push({
      role: "assistant",
      content: "I could not answer that just now.",
      error: error.message,
      mode: "extractive_fallback",
    });
  } finally {
    state.pending = false;
    if (button) button.disabled = false;
    renderLog(log);
    input?.focus();
  }
}

export async function render(root, ctx) {
  root.innerHTML = `
    ${ui.pageHead(
      "AI assistant",
      t("A conversation, not a document dump. Answers use your documents when they are relevant, and every cited source stays one click away."),
      `<button class="btn" type="button" id="chat-new">${t("New chat")}</button>`
    )}
    <div id="chat-setup"></div>
    <div class="card chat-shell">
      <div class="chat-log" id="chat-log"></div>
      <form class="chat-composer" id="chat-form">
        <textarea class="input" id="chat-input" rows="2" maxlength="4000"
                  placeholder="${ui.escapeHtml(t("Ask anything... (Enter to send, Shift+Enter for a new line)"))}"></textarea>
        <button class="btn primary" id="chat-send" type="submit">${t("Send")}</button>
      </form>
      <div class="chat-toolbar">
        <label class="small muted" style="display:flex;gap:6px;align-items:center">
          <input type="checkbox" id="chat-use-documents" ${state.useDocuments ? "checked" : ""} />
          ${t("Use my documents")}
        </label>
        <span class="spacer"></span>
        <span class="small muted" id="chat-status">${
          state.pending ? t("Thinking...") : t("{n} questions in this chat", { n: state.messages.filter((m) => m.role === "user").length })
        }</span>
      </div>
    </div>`;

  const log = root.querySelector("#chat-log");
  const setup = root.querySelector("#chat-setup");
  renderSetup(setup);
  renderLog(log);

  root.querySelector("#chat-form").addEventListener("submit", (event) => {
    event.preventDefault();
    send();
  });

  const input = root.querySelector("#chat-input");
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send();
    }
  });
  input.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 160)}px`;
  });

  root.querySelector("#chat-use-documents").addEventListener("change", (event) => {
    state.useDocuments = event.target.checked;
  });

  root.querySelector("#chat-new").addEventListener("click", () => {
    state.messages = [];
    renderLog(log);
    input.focus();
  });

  // The status strip is optional: a missing system payload must not block chat.
  if (!state.chatConfig) {
    try {
      const info = ctx.system || (await api.systemInfo());
      state.chatConfig = info.chat || null;
      renderSetup(setup);
    } catch {
      // Leave the neutral state; a failed turn surfaces the real error.
    }
  }

  input.focus();

  if (state.pendingQuestion) {
    const question = state.pendingQuestion;
    state.pendingQuestion = "";
    await send(question);
  }
}
