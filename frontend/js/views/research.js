// Research panel: run the judged evaluation and compare retrieval systems.

import { api } from "../api.js?v=20261211";
import * as ui from "../ui.js?v=20261211";
import { t } from "../i18n.js?v=20261211";

const state = {
  methods: ["keyword", "bm25", "semantic", "hybrid"],
  topK: 5,
  alpha: 0.5,
  fusion: "weighted",
  latest: null,
  queries: null,
  running: false,
};

function hasReport(latest) {
  return Boolean(latest && latest.systems && Object.keys(latest.systems).length);
}

function metricDefinitions(topK) {
  return [
    { key: `precision@${topK}_mean`, label: `P@${topK}`, digits: 4, higher: true },
    { key: `recall@${topK}_mean`, label: `R@${topK}`, digits: 4, higher: true },
    { key: `ndcg@${topK}_mean`, label: `NDCG@${topK}`, digits: 4, higher: true },
    { key: "mrr_mean", label: "MRR", digits: 4, higher: true },
    { key: "latency_mean_ms", label: "Mean ms", digits: 2, higher: false },
    { key: "latency_median_ms", label: "Median ms", digits: 2, higher: false },
  ];
}

function aggregateTable(latest) {
  const topK = latest.top_k;
  const systems = latest.systems;
  const names = Object.keys(systems);
  const defs = metricDefinitions(topK);
  const best = {};
  for (const def of defs) {
    const values = names.map((name) => systems[name][def.key]).filter((value) => typeof value === "number");
    best[def.key] = def.higher ? Math.max(...values) : Math.min(...values);
  }
  return `<table class="table">
      <thead><tr><th>${t("System")}</th>${defs.map((def) => `<th class="num">${def.label}</th>`).join("")}<th class="num">${t("Empty")}</th></tr></thead>
      <tbody>${names
        .map(
          (name) => `<tr>
            <td><strong>${ui.escapeHtml(ui.methodLabel(name))}</strong></td>
            ${defs
              .map((def) => {
                const value = systems[name][def.key];
                const isBest = value === best[def.key] && names.length > 1;
                return `<td class="num"><span class="${isBest ? "best" : ""}" style="padding:2px 5px">${Number(value).toFixed(def.digits)}</span></td>`;
              })
              .join("")}
            <td class="num">${systems[name].zero_result_queries}</td>
          </tr>`
        )
        .join("")}</tbody>
    </table>`;
}

function deltaCards(latest) {
  const deltas = latest.hybrid_vs_bm25 || {};
  const entries = Object.entries(deltas);
  if (!entries.length) return "";
  return `<div class="grid cols-4" style="margin-top:16px">
    ${entries
      .map(([metric, delta]) => {
        const positive = delta.absolute_delta > 0;
        const neutral = Math.abs(delta.absolute_delta) < 1e-9;
        return `<div class="card stat">
          <div class="label">${ui.escapeHtml(metric.replace(/_mean$/, "").replace(/_/g, " "))}</div>
          <div class="value" style="font-size:21px;color:${neutral ? "var(--text)" : positive ? "var(--green)" : "var(--red)"}">
            ${delta.absolute_delta > 0 ? "+" : ""}${delta.absolute_delta.toFixed(4)}
          </div>
          <div class="meta">BM25 ${delta.bm25.toFixed(4)} → hybrid ${delta.hybrid.toFixed(4)}${
            delta.relative_percent !== null ? ` (${delta.relative_percent > 0 ? "+" : ""}${delta.relative_percent}%)` : ""
          }</div>
        </div>`;
      })
      .join("")}
  </div>`;
}

function byTypeTable(latest) {
  const topK = latest.top_k;
  const byType = latest.by_query_type || {};
  const types = Object.keys(byType);
  if (!types.length) return "";
  return `<table class="table">
      <thead><tr><th>${t("Query type")}</th><th>${t("System")}</th><th class="num">P@${topK}</th><th class="num">R@${topK}</th><th class="num">NDCG@${topK}</th><th class="num">MRR</th><th class="num">n</th></tr></thead>
      <tbody>${types
        .map((type) =>
          Object.entries(byType[type])
            .map(
              ([method, stats], index) => `<tr>
                <td>${index === 0 ? `<span class="badge">${ui.escapeHtml(type)}</span>` : ""}</td>
                                <td>${ui.escapeHtml(ui.methodLabel(method))}</td>
                <td class="num">${stats[`precision@${topK}_mean`].toFixed(3)}</td>
                <td class="num">${stats[`recall@${topK}_mean`].toFixed(3)}</td>
                <td class="num">${stats[`ndcg@${topK}_mean`].toFixed(3)}</td>
                <td class="num">${stats.mrr_mean.toFixed(3)}</td>
                <td class="num">${stats.queries}</td>
              </tr>`
            )
            .join("")
        )
        .join("")}</tbody>
    </table>`;
}

function perQueryDetails(latest) {
  const topK = latest.top_k;
  return Object.entries(latest.systems)
    .map(
      ([method, stats]) => `<details style="margin-bottom:10px">
        <summary>${ui.escapeHtml(ui.methodLabel(method))} — ${stats.queries} ${t("queries")}</summary>
        <table class="table">
          <thead><tr><th>${t("Query")}</th><th class="num">P@${topK}</th><th class="num">R@${topK}</th><th class="num">NDCG@${topK}</th><th class="num">MRR</th><th class="num">ms</th><th>${t("Retrieved")}</th></tr></thead>
          <tbody>${stats.per_query
            .map(
              (row) => `<tr>
                <td><span class="badge">${ui.escapeHtml(row.qid)}</span> ${ui.escapeHtml(row.query)}<div class="small muted">${ui.escapeHtml(row.query_type)}</div></td>
                <td class="num">${row[`precision@${topK}`].toFixed(3)}</td>
                <td class="num">${row[`recall@${topK}`].toFixed(3)}</td>
                <td class="num">${row[`ndcg@${topK}`].toFixed(3)}</td>
                <td class="num">${row.mrr.toFixed(3)}</td>
                <td class="num">${row.latency_ms.toFixed(1)}</td>
                <td class="mono">${row.retrieved.map((id) => ui.escapeHtml(id)).join(", ") || "-"}</td>
              </tr>`
            )
            .join("")}</tbody>
        </table>
      </details>`
    )
    .join("");
}

function environmentCard(latest) {
  const env = latest.environment || {};
  const rows = [
    ["Run at", latest.run_at],
    ["Queries / judgments", `${latest.query_set?.queries ?? "-"} / ${latest.query_set?.judgments ?? "-"}`],
    ["Top-k", latest.top_k],
    ["Hybrid fusion", `${latest.fusion} (alpha ${latest.alpha})`],
    ["Semantic model", `${env.semantic_model} (${env.semantic_status})`],
    ["Embedding index", `${env.semantic_index_source} in ${env.embedding_cache_seconds}s`],
    ["BM25", env.bm25_settings ? `k1=${env.bm25_settings.k1}, b=${env.bm25_settings.b}` : "-"],
    ["Preprocessing", env.preprocessing ? `stop words: ${env.preprocessing.stopwords}, stemming: ${env.preprocessing.stemming}` : "-"],
    ["Index", env.index ? `${env.index.documents} records, ${env.index.vocabulary_terms} terms, ${env.index.postings} postings` : "-"],
    ["Runtime", env.python ? `Python ${env.python} on ${env.platform}` : "-"],
  ];
  return `<div class="card">
      <h2>${t("Run configuration")}</h2>
      <table class="table"><tbody>${rows
        .map(
          ([key, value]) =>
            `<tr><td class="muted" style="width:170px">${ui.escapeHtml(t(key))}</td><td class="mono">${ui.escapeHtml(String(value ?? "-"))}</td></tr>`
        )
        .join("")}</tbody></table>
      ${
        (latest.warnings || []).length
          ? `<div class="notice" style="margin-top:12px"><strong>Warnings</strong><ul style="margin:6px 0 0;padding-left:18px">${latest.warnings
              .map((warning) => `<li>${ui.escapeHtml(warning)}</li>`)
              .join("")}</ul></div>`
          : ""
      }
    </div>`;
}

function queriesCard() {
  const payload = state.queries;
  if (!payload) return "";
  return `<div class="card">
      <h2>${t("Evaluation query set")}</h2>
      <p class="card-sub">${ui.escapeHtml(payload.collection || "")} — graded relevance: 2 = highly relevant, 1 = partially relevant. Judgments were written before any retrieval run and were not revised afterwards.</p>
      <details>
        <summary>${t("Show queries and their relevance judgments", { n: payload.count })}</summary>
        <table class="table">
          <thead><tr><th>ID</th><th>${t("Query")}</th><th>${t("Type")}</th><th>${t("Judged relevant")}</th></tr></thead>
          <tbody>${payload.queries
            .map(
              (query) => `<tr>
                <td><span class="badge">${ui.escapeHtml(query.qid)}</span></td>
                <td>${ui.escapeHtml(query.query)}<div class="small muted">${ui.escapeHtml(query.rationale || "")}</div></td>
                <td>${ui.escapeHtml(query.query_type)}</td>
                <td class="mono">${query.relevant
                  .map((id) => `${ui.escapeHtml(id)}${query.judgments[id] === 2 ? "*" : ""}`)
                  .join(", ")}</td>
              </tr>`
            )
            .join("")}</tbody>
        </table>
      </details>
    </div>`;
}

function renderLatest(host) {
  const latest = state.latest;
  if (!hasReport(latest)) {
    host.innerHTML = `<div class="card">
        <h2>${t("No evaluation run yet")}</h2>
        <p class="card-sub">${t("Run the evaluation to measure all selected systems on the judged query set. Numbers appear only after the run completes; nothing is pre-filled or estimated.")}</p>
        <div class="row">
          <button class="btn primary" id="run-first">${t("Run evaluation now")}</button>
          <span class="small muted">${t("24 queries × selected systems, typically a few seconds on CPU.")}</span>
        </div>
      </div>`;
    host.querySelector("#run-first")?.addEventListener("click", runEvaluation);
    return;
  }

  host.innerHTML = `
    <div class="card">
      <div class="row between" style="margin-bottom:12px">
        <div>
          <h2 style="margin:0">${t("Aggregate results")}</h2>
          <div class="small muted">Unweighted means over ${latest.systems[Object.keys(latest.systems)[0]].queries} judged queries. Green cell = best value for that metric.</div>
        </div>
        <div class="row">
          <a class="btn small" href="${api.reportUrl("markdown")}" target="_blank" rel="noopener">${t("Download Markdown")}</a>
          <a class="btn small" href="${api.reportUrl("json")}" target="_blank" rel="noopener">${t("Download JSON")}</a>
        </div>
      </div>
      ${aggregateTable(latest)}
    </div>
    ${deltaCards(latest)}
    <div class="grid cols-2" style="margin-top:16px">
      <div class="card">
        <h2>${t("By query type")}</h2>
        <p class="card-sub">Aggregate means can hide where a system wins or loses.</p>
        ${byTypeTable(latest)}
      </div>
      ${environmentCard(latest)}
    </div>
    <div class="card" style="margin-top:16px">
      <h2>${t("Per-query results")}</h2>
      <p class="card-sub">Every figure above is derived from these rows, including the exact documents each system returned.</p>
      ${perQueryDetails(latest)}
    </div>
    ${queriesCard()}`;
}

async function runEvaluation() {
  if (state.running) return;
  state.running = true;
  const button = document.getElementById("run-evaluation");
  ui.loadingButton(button, true, t("Running evaluation..."));
  const status = document.getElementById("run-status");
  if (status) status.textContent = t("Indexing current data and ranking every query for each selected system...");
  try {
    const payload = {
      methods: state.methods,
      top_k: state.topK,
      fusion: state.fusion,
    };
    if (state.methods.includes("hybrid")) payload.alpha = state.alpha;
    state.latest = await api.runEvaluation(payload);
    state.queries = state.queries || (await api.evaluationQueries());
    renderLatest(document.getElementById("evaluation-output"));
    ui.toast(t("Evaluation finished; report written to reports/"), "success");
  } catch (error) {
    ui.toast(error.message, "error");
    if (status) status.textContent = `Failed: ${error.message}`;
  } finally {
    state.running = false;
    ui.loadingButton(button, false);
  }
}

function controls(meta) {
  return `<div class="card">
      <h2>${t("Run a new evaluation")}</h2>
      <div class="row" style="margin-bottom:12px">
        ${["keyword", "bm25", "semantic", "hybrid"]
          .map(
            (method) => `<label class="row small" style="gap:6px">
              <input type="checkbox" data-eval-method="${method}" ${state.methods.includes(method) ? "checked" : ""} />
              ${ui.methodLabel(method)}
            </label>`
          )
          .join("")}
      </div>
      <div class="inline-fields">
        <div class="field">
          <label for="eval-topk">${t("Cut-off k")}</label>
          <select class="select" id="eval-topk">
            ${[5, 10]
              .map((value) => `<option value="${value}"${state.topK === value ? " selected" : ""}>${value}</option>`)
              .join("")}
          </select>
        </div>
        <div class="field">
          <label for="eval-fusion">${t("Hybrid fusion")}</label>
          <select class="select" id="eval-fusion">
            <option value="weighted"${state.fusion === "weighted" ? " selected" : ""}>${t("Weighted min-max")}</option>
            <option value="rrf"${state.fusion === "rrf" ? " selected" : ""}>${t("Reciprocal rank fusion")}</option>
          </select>
        </div>
        <div class="field">
          <label for="eval-alpha">${t("Hybrid alpha")}: <span id="eval-alpha-value">${state.alpha.toFixed(2)}</span></label>
          <input type="range" id="eval-alpha" min="0" max="1" step="0.05" value="${state.alpha}" />
          <span class="hint">${t("0 = BM25 only, 1 = semantic only")}</span>
        </div>
      </div>
      <div class="row" style="margin-top:14px">
        <button class="btn primary" id="run-evaluation">${t("Run evaluation")}</button>
        <span class="small muted" id="run-status">${t("Runs against your own documents and the 24 pre-judged queries.")}</span>
      </div>
    </div>`;
}

export async function render(root, ctx) {
  root.innerHTML = `
    ${ui.pageHead(
      "Research and evaluation",
      "Compare traditional keyword search, BM25, semantic retrieval and hybrid fusion on the same collection and query set. This is the academic core of the project, not a dashboard decoration."
    )}
    <div class="notice info" style="margin-bottom:16px">
      <strong>Research question:</strong> does combining lexical and semantic retrieval improve relevance and ranking quality for English-language university academic documents, compared with keyword and BM25 retrieval? The measurements below are produced live by the running system.
    </div>
    <div id="evaluation-controls" style="margin-bottom:16px">${controls(ctx.meta || {})}</div>
    <div id="evaluation-output">${ui.skeletonList(3)}</div>`;

  root.querySelector("#run-evaluation").addEventListener("click", runEvaluation);
  root.querySelectorAll("[data-eval-method]").forEach((checkbox) => {
    checkbox.addEventListener("change", () => {
      state.methods = [...root.querySelectorAll("[data-eval-method]:checked")].map(
        (input) => input.dataset.evalMethod
      );
      if (!state.methods.length) {
        state.methods = [checkbox.dataset.evalMethod];
        checkbox.checked = true;
        ui.toast(t("Keep at least one retrieval system selected"), "error");
      }
    });
  });
  root.querySelector("#eval-topk").addEventListener("change", (event) => {
    state.topK = Number(event.target.value);
  });
  root.querySelector("#eval-fusion").addEventListener("change", (event) => {
    state.fusion = event.target.value;
  });
  root.querySelector("#eval-alpha").addEventListener("input", (event) => {
    state.alpha = Number(event.target.value);
    root.querySelector("#eval-alpha-value").textContent = state.alpha.toFixed(2);
  });

  try {
    const [latest, queries] = await Promise.all([api.evaluationLatest(), api.evaluationQueries()]);
    state.latest = latest;
    state.queries = queries;
    renderLatest(root.querySelector("#evaluation-output"));
  } catch (error) {
    root.querySelector("#evaluation-output").innerHTML = `<div class="notice err">${ui.escapeHtml(error.message)}</div>`;
  }
}
