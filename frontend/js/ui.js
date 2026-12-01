// Shared rendering helpers: escaping, badges, dates, highlighting, modals, toasts.

import { getLocale, t } from "./i18n.js?v=20261211";

const CATEGORY_LABELS = {
  course_description: "Course description",
  lecture_notes: "Lecture notes",
  assignment: "Assignment",
  project: "Project",
  exam_schedule: "Exam",
  announcement: "Announcement",
  study_notes: "Study notes",
  task: "Task",
  other: "Other",
};

const CATEGORY_STYLES = {
  lecture_notes: "accent",
  assignment: "amber",
  exam_schedule: "red",
  project: "blue",
  study_notes: "green",
  course_description: "blue",
  announcement: "",
  task: "accent",
  other: "",
};

export const METHOD_LABELS = {
  keyword: "Keyword baseline",
  bm25: "BM25",
  semantic: "Semantic",
  hybrid: "Hybrid",
};

export function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function categoryLabel(category) {
  return t(CATEGORY_LABELS[category] || category || "Other");
}

export function categoryBadge(category) {
  const style = CATEGORY_STYLES[category] ?? "";
  return `<span class="badge ${style}">${escapeHtml(categoryLabel(category))}</span>`;
}

export function priorityBadge(priority) {
  const style = priority === "high" ? "red" : priority === "low" ? "" : "amber";
  return `<span class="badge ${style}">${escapeHtml(t(`${priority} priority`))}</span>`;
}

export function methodLabel(method) {
  return t(METHOD_LABELS[method] || method);
}

export function methodBadge(method) {
  return `<span class="badge accent">${escapeHtml(methodLabel(method))}</span>`;
}

export function fmtDate(iso) {
  if (!iso) return t("No date");
  const parsed = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleDateString(getLocale() === "ar" ? "ar" : "en-GB", {
    day: "numeric", month: "short", year: "numeric",
  });
}

export function fmtDateTime(value) {
  if (!value) return "";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleString("en-GB", {
    day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
  });
}

export function todayISO() {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 10);
}

export function relativeDays(iso) {
  if (!iso) return "";
  const today = new Date(`${todayISO()}T00:00:00`);
  const target = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(target.getTime())) return "";
  const days = Math.round((target - today) / 86400000);
  if (days === 0) return t("Today");
  if (days === 1) return t("Tomorrow");
  if (days === -1) return t("Yesterday");
  if (days < 0) return t("{n} days overdue", { n: Math.abs(days) });
  return t("In {n} days", { n: days });
}

export function isOverdue(iso) {
  return Boolean(iso) && iso < todayISO();
}

export function dateChip(iso) {
  if (!iso) return `<div class="date-chip"><span class="m">TBD</span></div>`;
  const parsed = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) {
    return `<div class="date-chip"><span class="m">--</span></div>`;
  }
  const day = parsed.getDate();
  const month = parsed.toLocaleDateString(getLocale() === "ar" ? "ar" : "en-GB", { month: "short" });
  return `<div class="date-chip"><span class="d">${day}</span><span class="m">${month}</span></div>`;
}

export function highlight(text, query) {
  const escaped = escapeHtml(text);
  const words = (query || "")
    .split(/\s+/)
    .map((word) => word.replace(/[^\p{L}\p{N}]/gu, ""))
    .filter((word) => word.length >= 3);
  if (!words.length) return escaped;
  const unique = [...new Set(words.map((word) => word.toLowerCase()))];
  const pattern = new RegExp(`(${unique.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "gi");
  return escaped.replace(pattern, "<mark>$1</mark>");
}

export function scorePills(scoreDetails) {
  if (!scoreDetails) return "";
  return Object.entries(scoreDetails)
    .filter(([, value]) => value !== null && value !== undefined)
    .map(([key, value]) => {
      const label = key.replace(/_/g, " ");
      return `<span class="score-pill">${escapeHtml(label)}: ${Number(value).toFixed(4)}</span>`;
    })
    .join("");
}

export function matchedTerms(terms) {
  if (!terms || !terms.length) return "";
  return terms.map((term) => `<span class="term">${escapeHtml(term)}</span>`).join("");
}

export function toast(message, type = "info") {
  const host = document.getElementById("toasts");
  if (!host) return;
  const node = document.createElement("div");
  node.className = `toast ${type === "error" ? "err" : type === "success" ? "ok" : ""}`;
  node.textContent = message;
  host.appendChild(node);
  setTimeout(() => node.remove(), 4500);
}

export function loadingButton(button, loading, busyLabel = "Working...") {
  if (!button) return;
  if (loading) {
    button.dataset.label = button.innerHTML;
    button.disabled = true;
    button.innerHTML = `<span class="spinner"></span> ${escapeHtml(t(busyLabel))}`;
  } else {
    button.disabled = false;
    if (button.dataset.label) button.innerHTML = button.dataset.label;
  }
}

export function openModal(title, bodyHtml, options = {}) {
  const host = document.getElementById("modal-root");
  const backdrop = document.createElement("div");
  backdrop.className = "modal-backdrop";
  backdrop.innerHTML = `
    <div class="modal ${options.wide ? "wide" : ""}" role="dialog" aria-modal="true" aria-label="${escapeHtml(title)}">
      <div class="modal-head">
        <h3>${escapeHtml(title)}</h3>
        <button class="icon-btn" type="button" data-close aria-label="Close dialog">&times;</button>
      </div>
      <div class="modal-body">${bodyHtml}</div>
      ${options.footer ? `<div class="modal-actions">${options.footer}</div>` : ""}
    </div>`;
  host.appendChild(backdrop);

  let closed = false;
  const onKey = (event) => {
    if (event.key === "Escape") close();
  };
  function close() {
    if (closed) return;
    closed = true;
    backdrop.remove();
    document.removeEventListener("keydown", onKey);
    if (options.onClose) options.onClose();
  }
  document.addEventListener("keydown", onKey);
  backdrop.addEventListener("click", (event) => {
    if (event.target === backdrop || event.target.closest("[data-close]")) close();
  });

  return { root: backdrop, close, body: backdrop.querySelector(".modal-body") };
}

export function confirmDialog({ title, message, confirmLabel = "Delete" }) {
  return new Promise((resolve) => {
    let settled = false;
    const finish = (value) => {
      if (settled) return;
      settled = true;
      modal.close();
      resolve(value);
    };
    const modal = openModal(
      title,
      `<p class="small" style="margin:0">${escapeHtml(t(message))}</p>`,
      {
        footer: `<button class="btn" type="button" data-cancel>${escapeHtml(t("Cancel"))}</button>
                 <button class="btn danger" type="button" data-confirm>${escapeHtml(t(confirmLabel))}</button>`,
        onClose: () => finish(false),
      }
    );
    modal.root.querySelector("[data-cancel]").addEventListener("click", () => finish(false));
    modal.root.querySelector("[data-confirm]").addEventListener("click", () => finish(true));
  });
}

export function emptyState(title, detail) {
  return `<div class="empty"><strong>${escapeHtml(t(title))}</strong>${escapeHtml(t(detail))}</div>`;
}

export function pageHead(title, subtitle, actionsHtml = "") {
  return `<div class="page-head">
      <div><h1>${escapeHtml(t(title))}</h1><p>${subtitle}</p></div>
      ${actionsHtml ? `<div class="page-actions">${actionsHtml}</div>` : ""}
    </div>`;
}

export function skeletonList(count = 3) {
  return Array.from({ length: count })
    .map(() => '<div class="skeleton" style="margin-bottom:10px"></div>')
    .join("");
}
