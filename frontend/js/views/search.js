// Smart search: one query, four retrieval systems, inspectable rankings.

import { api } from "../api.js?v=20261211";
import * as ui from "../ui.js?v=20261211";
import { openDocumentView } from "./documents.js?v=20261204";
import { setAssistantQuestion } from "./assistant.js?v=20261204";
import { t } from "../i18n.js?v=20261211";

const state = {
  query: "",
  method: "hybrid",
  topK: 10,
  alpha: 0.5,
  fusion: "weighted",
  category: "",
  course: "",
  dueBefore: "",
  includeTasks: true,
  lastResponse: null,
  comparison: null,
  showDetails: new Set(),
};

const EXAMPLES = [
  "What assignments do I need to complete before Wednesday?",
  "Show me all upcoming exams",
  "Find the lecture notes related to database normalization",
  "Which tasks have deadlines this week?",
  "What should I study before my statistics exam?",
];

export function setSearchQuery(query) {
  state.query = query;
}

function methodTabs() {
  return `<div class="method-tabs" role="tablist" aria-label="Retrieval method">
    ${["keyword", "bm25", "semantic", "hybrid"]
      .map(
        (method) => `<button class="method-tab ${state.method === method ? "active" : ""}"
          data-method="${method}" role="tab" aria-selected="${state.method === method}">${ui.methodLabel(method)}</button>`
      )
      .join("")}
  </div>`;
}

function filterPanel(meta) {
  return `<details ${state.category || state.course || state.dueBefore || !state.includeTasks ? "open" : ""} style="margin-top:12px">
    <summary>${t("Metadata filters")} <span class="muted small">${t("(applied after retrieval, before ranking)")}</span></summary>
    <div class="inline-fields">
      <div class="field">
        <label for="filter-category">${t("Category")}</label>
        <select class="select" id="filter-category">
          <option value="">${t("All categories")}</option>
          ${(meta.categories || [])
            .map(
              (category) =>
                `<option value="${category}"${state.category === category ? " selected" : ""}>${ui.categoryLabel(category)}</option>`
            )
            .join("")}
        </select>
      </div>
      <div class="field">
        <label for="filter-course">${t("Course")}</label>
        <select class="select" id="filter-course">
          <option value="">${t("All courses")}</option>
          ${(meta.courses || [])
            .map(
              (course) =>
                `<option value="${ui.escapeHtml(course)}"${state.course === course ? " selected" : ""}>${ui.escapeHtml(course)}</option>`
            )
            .join("")}
        </select>
      </div>
      <div class="field">
        <label for="filter-due">${t("Due on or before")}</label>
        <input class="input" type="date" id="filter-due" value="${state.dueBefore}" />
      </div>
      <div class="field">
        <label for="filter-tasks">${t("Include task records")}</label>
        <select class="select" id="filter-tasks">
          <option value="yes"${state.includeTasks ? " selected" : ""}>${t("Yes")}</option>
          <option value="no"${state.includeTasks ? "" : " selected"}>${t("No")}</option>
        </select>
      </div>
    </div>
    <div class="row" style="margin-top:10px">
      <button class="btn small" id="clear-filters" type="button">${t("Clear filters")}</button>
      <span class="small muted">${t("Filters restrict candidates; they do not change the ranking formula.")}</span>
    </div>
  </details>`;
}

function resultHtml(result, index) {
  const detailsOpen = state.showDetails.has(result.doc_id);
  const matched = result.matched_terms?.length
    ? `<div class="small muted" style="margin-top:8px">${t("Matched index terms:")} ${ui.matchedTerms(result.matched_terms)}</div>`
    : "";
  return `<article class="result">
      <div class="result-head">
        <div class="rank">${index + 1}</div>
        <div style="flex:1;min-width:0">
          <h3 class="result-title">${ui.escapeHtml(result.title)}</h3>
          <div class="result-meta">
            ${ui.categoryBadge(result.category)}
            ${result.course ? `<span class="badge">${ui.escapeHtml(result.course)}</span>` : ""}
            <span class="badge">${ui.escapeHtml(result.doc_id)}</span>
            ${result.due_date ? `<span class="badge amber">${t("Due {date}", { date: ui.fmtDate(result.due_date) })}</span>` : ""}
            ${result.source === "task" ? `<span class="badge accent">${t("task record")}</span>` : ""}
            <span class="score-strip">${ui.scorePills(result.score_details)}</span>
          </div>
          <p class="result-snippet">${ui.highlight(result.snippet, state.query)}</p>
          ${matched}
          ${detailsOpen ? detailsHtml(result) : ""}
          <div class="result-actions">
            <button class="btn small" data-open="${ui.escapeHtml(result.doc_id)}">${t("Open document")}</button>
            <button class="btn small" data-details="${ui.escapeHtml(result.doc_id)}">${detailsOpen ? t("Hide scoring") : t("Why this rank?")}</button>
            <button class="btn small ghost" data-ask="${ui.escapeHtml(result.doc_id)}">${t("Ask about this")}</button>
          </div>
        </div>
      </div>
    </article>`;
}

function detailsHtml(result) {
  const details = result.score_details || {};
  const rows = Object.entries(details)
    .filter(([, value]) => value !== null && value !== undefined)
    .map(
      ([key, value]) =>
        `<tr><td>${ui.escapeHtml(key.replace(/_/g, " "))}</td><td class="num">${Number(value).toFixed(5)}</td></tr>`
    )
    .join("");
  return `<div class="details-panel">
      <strong>${t("How this score was produced")} (${ui.escapeHtml(ui.methodLabel(state.method))})</strong>
      <table class="table" style="margin-top:8px">
        <tbody>${rows}</tbody>
      </table>
      ${
        state.method === "hybrid"
          ? `<p style="margin:8px 0 0">Hybrid score = alpha &times; semantic<sub>normalised</sub> + (1 - alpha) &times; lexical<sub>normalised</sub>, with alpha = ${state.alpha.toFixed(2)}. Normalisation is min-max over each retriever's candidate list.</p>`
          : ""
      }
      ${
        state.method === "keyword"
          ? `<p style="margin:8px 0 0">Coordination score: number of distinct query terms found, plus 0.001 &times; total term frequency as a tie-breaker.</p>`
          : ""
      }
      ${
        state.method === "semantic"
          ? `<p style="margin:8px 0 0">Cosine similarity between the MiniLM embedding of the query and the document.</p>`
          : ""
      }
    </div>`;
}

function resultsSummary(response) {
  const notes = (response.notes || [])
    .map((note) => `<div class="notice" style="margin-bottom:10px">${ui.escapeHtml(note)}</div>`)
    .join("");
  const alphaNote =
    response.method === "hybrid" && response.method_details?.alpha !== undefined
      ? ` &middot; alpha ${Number(response.method_details.alpha).toFixed(2)} &middot; ${
          response.method_details.fusion
        } fusion`
      : "";
  return `${notes}
    <div class="row between" style="margin-bottom:12px">
      <div class="small muted">
        <strong>${response.result_count}</strong> ${t("results")} ·
        <strong>${response.latency_ms}</strong> ms &middot; ${ui.escapeHtml(ui.methodLabel(response.method))}${alphaNote}
      </div>
      <div class="small muted">${ui.escapeHtml(response.method_details?.implementation || "")}</div>
    </div>`;
}

function comparisonHtml(payload) {
  const columns = ["keyword", "bm25", "semantic", "hybrid"]
    .map((method) => {
      const response = payload.methods[method];
      const items = (response?.results || [])
        .map(
          (result, index) => `<div class="compare-item">
            <span class="t">${index + 1}. ${ui.escapeHtml(result.title)}</span>
            <span class="s">${ui.escapeHtml(result.doc_id)} &middot; score ${Number(result.score).toFixed(4)} &middot; ${response.latency_ms} ms</span>
          </div>`
        )
        .join("");
      return `<div class="compare-col">
          <h4>${ui.methodLabel(method)}</h4>
          <div class="small muted" style="margin-bottom:6px">${t("{n} results", { n: response?.result_count ?? 0 })}</div>
          ${items || `<div class="small muted">${t("No results")}</div>`}
        </div>`;
    })
    .join("");
  return `<div class="card" style="margin-top:16px">
      <div class="row between" style="margin-bottom:12px">
        <h2 style="margin:0">${t("Side-by-side comparison")}</h2>
        <span class="small muted">${t("Same query, same top {n}, four ranking functions", { n: payload.top_k })}</span>
      </div>
      <div class="compare-grid">${columns}</div>
    </div>`;
}

function renderResults(host) {
  if (!state.lastResponse && !state.comparison) {
    host.innerHTML = `<div class="card">
        <h2>${t("Start with a question")}</h2>
        <p class="card-sub">${t("These examples are real queries from the evaluation set. Click one to run it through the selected retrieval method.")}</p>
        <div class="row">
          ${EXAMPLES.map(
            (example) => `<button class="btn small" data-example="${ui.escapeHtml(example)}">${ui.escapeHtml(example)}</button>`
          ).join("")}
        </div>
      </div>`;
    host.querySelectorAll("[data-example]").forEach((button) => {
      button.addEventListener("click", () => {
        state.query = button.dataset.example;
        const input = document.getElementById("search-query");
        if (input) input.value = state.query;
        runSearch();
      });
    });
    return;
  }

  const parts = [];
  if (state.lastResponse) {
    parts.push(`<div class="card" style="margin-bottom:14px">
      <div class="row between">
        <div>
          <h2 style="margin:0 0 2px">${t("Results")}</h2>
          <div class="small muted">"${ui.escapeHtml(state.lastResponse.query)}"</div>
        </div>
      </div>
    </div>`);
    parts.push(resultsSummary(state.lastResponse));
    if (!state.lastResponse.results.length) {
      parts.push(
        ui.emptyState(
          "No documents matched",
          "Try fewer or different words, switch to the semantic method, or clear the filters."
        )
      );
    }
    parts.push(
      state.lastResponse.results.map((result, index) => resultHtml(result, index)).join("")
    );
  }
  if (state.comparison) parts.push(comparisonHtml(state.comparison));
  host.innerHTML = parts.join("");

  // Keep the header tabs in sync when the method changed from a result panel.
  document.querySelectorAll("[data-method]").forEach((button) => {
    button.classList.toggle("active", button.dataset.method === state.method);
    button.setAttribute("aria-selected", String(button.dataset.method === state.method));
  });
  document.querySelectorAll("[data-method]").forEach((button) => {
    button.addEventListener("click", () => {
      state.method = button.dataset.method;
      runSearch();
    });
  });
  host.querySelectorAll("[data-open]").forEach((button) => {
    button.addEventListener("click", () => openDocumentView(button.dataset.open));
  });
  host.querySelectorAll("[data-details]").forEach((button) => {
    button.addEventListener("click", () => {
      const docId = button.dataset.details;
      if (state.showDetails.has(docId)) state.showDetails.delete(docId);
      else state.showDetails.add(docId);
      renderResults(host);
    });
  });
  host.querySelectorAll("[data-ask]").forEach((button) => {
    button.addEventListener("click", () => {
      setAssistantQuestion(state.lastResponse?.query || state.query);
      window.location.hash = "#/assistant";
    });
  });
}

function searchPayload() {
  const payload = {
    query: state.query,
    method: state.method,
    top_k: state.topK,
    fusion: state.fusion,
    filters: {
      category: state.category || null,
      course: state.course || null,
      due_before: state.dueBefore || null,
      include_tasks: state.includeTasks,
    },
  };
  if (state.method === "hybrid") payload.alpha = state.alpha;
  return payload;
}

async function runSearch() {
  const host = document.getElementById("search-results");
  const input = document.getElementById("search-query");
  if (!host) return;
  state.query = (input?.value || state.query || "").trim();
  if (!state.query) {
          ui.toast(t("Type a question first"), "error");
      return;
    }
    state.comparison = null;
  state.showDetails.clear();
  host.innerHTML = `<div class="row" style="margin-bottom:10px"><span class="spinner"></span><span class="small muted">${t("Running {method} retrieval...", { method: ui.methodLabel(state.method) })}</span></div>${ui.skeletonList(3)}`;
  const button = document.getElementById("search-button");
  ui.loadingButton(button, true, t("Searching..."));
  try {
    state.lastResponse = await api.search(searchPayload());
    renderResults(host);
  } catch (error) {
    host.innerHTML = `<div class="notice err">${ui.escapeHtml(error.message)}</div>`;
  } finally {
    ui.loadingButton(button, false);
  }
}

async function runComparison() {
  const host = document.getElementById("search-results");
  if (!host) return;
  state.query = (document.getElementById("search-query")?.value || state.query || "").trim();
  if (!state.query) {
    ui.toast("Type a question first", "error");
    return;
  }
  const button = document.getElementById("compare-button");
  ui.loadingButton(button, true, t("Comparing..."));
  try {
    state.comparison = await api.compare(searchPayload());
    state.lastResponse = state.comparison.methods[state.method];
    renderResults(host);
  } catch (error) {
    ui.toast(error.message, "error");
  } finally {
    ui.loadingButton(button, false);
  }
}

export async function render(root, ctx) {
  root.innerHTML = `
    ${ui.pageHead(
      "Smart search",
      t("Retrieval first: every result is ranked by an explicit algorithm. Open a document, inspect its score, or compare all four systems on the same query.")
    )}
    <div class="card">
      <form id="search-form" class="searchbar">
        <input class="input" id="search-query" maxlength="400" placeholder="${ui.escapeHtml(t("Ask in natural English, e.g. which tasks have deadlines this week?"))}"
               value="${ui.escapeHtml(state.query)}" autocomplete="off" />
        <button class="btn primary" id="search-button" type="submit">${t("Search")}</button>
      </form>
      <div class="row between" style="margin-top:13px">
        ${methodTabs()}
        <div class="row">
          <label class="small muted" for="top-k">${t("Top results")}</label>
          <select class="select" id="top-k" style="width:82px">
            ${[5, 10, 15, 20]
              .map((value) => `<option value="${value}"${state.topK === value ? " selected" : ""}>${value}</option>`)
              .join("")}
          </select>
          <button class="btn" id="compare-button" type="button">${t("Compare all four")}</button>
        </div>
      </div>
      <div class="row" style="margin-top:12px" id="hybrid-controls">
        <label class="small muted" for="alpha">${t("Hybrid alpha (semantic weight)")}</label>
        <input type="range" id="alpha" min="0" max="1" step="0.05" value="${state.alpha}" style="width:180px" />
        <span class="badge accent" id="alpha-value">${state.alpha.toFixed(2)}</span>
        <label class="small muted" for="fusion">${t("Fusion")}</label>
        <select class="select" id="fusion" style="width:130px">
          <option value="weighted"${state.fusion === "weighted" ? " selected" : ""}>${t("Weighted")}</option>
          <option value="rrf"${state.fusion === "rrf" ? " selected" : ""}>RRF</option>
        </select>
      </div>
      ${filterPanel(ctx.meta || {})}
    </div>
    <div id="search-results" style="margin-top:18px"></div>`;

  const form = root.querySelector("#search-form");
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    runSearch();
  });
  root.querySelectorAll("[data-method]").forEach((button) => {
    button.addEventListener("click", () => {
      state.method = button.dataset.method;
      root.querySelectorAll("[data-method]").forEach((other) => {
        other.classList.toggle("active", other === button);
        other.setAttribute("aria-selected", String(other === button));
      });
      const hybridControls = root.querySelector("#hybrid-controls");
      if (hybridControls) hybridControls.style.display = state.method === "hybrid" ? "flex" : "none";
      if (state.lastResponse) runSearch();
    });
  });
  root.querySelector("#top-k").addEventListener("change", (event) => {
    state.topK = Number(event.target.value);
    if (state.lastResponse) runSearch();
  });
  root.querySelector("#alpha").addEventListener("input", (event) => {
    state.alpha = Number(event.target.value);
    root.querySelector("#alpha-value").textContent = state.alpha.toFixed(2);
  });
  root.querySelector("#alpha").addEventListener("change", () => {
    if (state.lastResponse && state.method === "hybrid") runSearch();
  });
  root.querySelector("#fusion").addEventListener("change", (event) => {
    state.fusion = event.target.value;
    if (state.lastResponse && state.method === "hybrid") runSearch();
  });
  root.querySelector("#compare-button").addEventListener("click", runComparison);
  root.querySelector("#filter-category").addEventListener("change", (event) => {
    state.category = event.target.value;
    if (state.lastResponse) runSearch();
  });
  root.querySelector("#filter-course").addEventListener("change", (event) => {
    state.course = event.target.value;
    if (state.lastResponse) runSearch();
  });
  root.querySelector("#filter-due").addEventListener("change", (event) => {
    state.dueBefore = event.target.value;
    if (state.lastResponse) runSearch();
  });
  root.querySelector("#filter-tasks").addEventListener("change", (event) => {
    state.includeTasks = event.target.value === "yes";
    if (state.lastResponse) runSearch();
  });
  root.querySelector("#clear-filters").addEventListener("click", () => {
    state.category = "";
    state.course = "";
    state.dueBefore = "";
    state.includeTasks = true;
    render(root, ctx);
  });

  const hybridControls = root.querySelector("#hybrid-controls");
  if (hybridControls && state.method !== "hybrid") hybridControls.style.display = "none";

  renderResults(root.querySelector("#search-results"));
}
