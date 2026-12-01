// Academic document management: list, filter, view, create, upload, edit, delete.

import { api } from "../api.js?v=20261211";
import * as ui from "../ui.js?v=20261211";
import { t } from "../i18n.js?v=20261211";

let context = null;
let state = { search: "", category: "" };
let searchTimer = null;

function optionList(values, selected, { blank = false, blankLabel = "Any" } = {}) {
  const parts = blank ? [`<option value="">${ui.escapeHtml(blankLabel)}</option>`] : [];
  for (const value of values) {
    const isSelected = value === selected ? " selected" : "";
    parts.push(`<option value="${ui.escapeHtml(value)}"${isSelected}>${ui.escapeHtml(ui.categoryLabel(value))}</option>`);
  }
  return parts.join("");
}

function categorySelectHtml(selected, id = "doc-category") {
  const categories = context?.meta?.categories || [];
  return `<select class="select" id="${id}" required>${optionList(categories, selected)}</select>`;
}

function documentFormHtml(doc = null) {
  const tags = (doc?.tags || []).join(", ");
  return `
    <form id="doc-form" class="modal-body" style="display:flex;flex-direction:column;gap:13px">
      <div class="field">
        <label for="doc-title">${t("Title")}</label>
        <input class="input" id="doc-title" name="title" maxlength="200" required
               value="${ui.escapeHtml(doc?.title || "")}" placeholder="e.g. CS301 Lecture 6: Transaction Isolation" />
      </div>
      <div class="inline-fields">
        <div class="field">
          <label for="doc-category">${t("Category")}</label>
          ${categorySelectHtml(doc?.category || "lecture_notes")}
        </div>
        <div class="field">
          <label for="doc-course">${t("Course")}</label>
          <input class="input" id="doc-course" name="course" maxlength="20"
                 value="${ui.escapeHtml(doc?.course || "")}" placeholder="CS301" />
        </div>
        <div class="field">
          <label for="doc-author">${t("Author")}</label>
          <input class="input" id="doc-author" name="author" maxlength="120"
                 value="${ui.escapeHtml(doc?.author || "")}" placeholder="Dr. Layla Hassan" />
        </div>
      </div>
      <div class="inline-fields">
        <div class="field">
          <label for="doc-created">${t("Created date")}</label>
          <input class="input" id="doc-created" name="created_at" type="date" value="${ui.escapeHtml(doc?.created_at || "")}" />
        </div>
        <div class="field">
          <label for="doc-due">${t("Due date")}</label>
          <input class="input" id="doc-due" name="due_date" type="date" value="${ui.escapeHtml(doc?.due_date || "")}" />
          <span class="hint">${t("Only exams and assignments need a date.")}</span>
        </div>
      </div>
      <div class="field">
        <label for="doc-tags">${t("Tags")}</label>
        <input class="input" id="doc-tags" name="tags" value="${ui.escapeHtml(tags)}" placeholder="normalization, 3nf, sql" />
        <span class="hint">${t("Comma-separated. Tags are stored with the document but are not indexed separately.")}</span>
      </div>
      <div class="field">
        <label for="doc-body">${t("Body")}</label>
        <textarea class="textarea" id="doc-body" name="body" rows="10" required
                  placeholder="Lecture notes, assignment brief, study notes...">${ui.escapeHtml(doc?.body || "")}</textarea>
        <span class="hint">${t("This text is what the four retrieval systems search. Minimum 20 characters.")}</span>
      </div>
      <div class="form-error notice err" id="doc-error" style="display:none"></div>
    </form>`;
}

function readDocumentForm(root) {
  const get = (id) => root.querySelector(`#${id}`)?.value?.trim() || "";
  const tags = get("doc-tags")
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean);
  return {
    title: get("doc-title"),
    category: get("doc-category"),
    course: get("doc-course") || null,
    author: get("doc-author") || null,
    created_at: get("doc-created") || null,
    due_date: get("doc-due") || null,
    tags,
    body: get("doc-body"),
  };
}

function showError(modal, message) {
  const box = modal.body.querySelector("#doc-error") || modal.body.querySelector("#upload-error");
  if (box) {
    box.textContent = message;
    box.style.display = "block";
  }
  ui.toast(message, "error");
}

export function openDocumentForm(doc = null, onSaved = null) {
    const modal = ui.openModal(doc ? `${t("Edit")} ${doc.doc_id}` : t("New document"), documentFormHtml(doc), {
    wide: true,
    footer: `<button class="btn" type="button" data-close>${t("Cancel")}</button>
             <button class="btn primary" type="submit" form="doc-form">${doc ? t("Save changes") : t("Create document")}</button>`,
  });

  const form = modal.root.querySelector("#doc-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submit = modal.root.querySelector('[type="submit"][form="doc-form"]');
    ui.loadingButton(submit, true, "Saving...");
    try {
      const payload = readDocumentForm(modal.root);
      const saved = doc
        ? await api.updateDocument(doc.doc_id, payload)
        : await api.createDocument(payload);
      ui.toast(doc ? `Updated ${saved.doc_id}` : `Created ${saved.doc_id}`, "success");
      modal.close();
      if (onSaved) await onSaved(saved);
      else await refreshAfterChange();
    } catch (error) {
      showError(modal, error.message);
    } finally {
      ui.loadingButton(submit, false);
    }
  });
}

function uploadFormHtml() {
  return `
    <form id="upload-form" class="modal-body" style="display:flex;flex-direction:column;gap:13px">
      <div class="field">
        <label for="upload-file">${t("File (.txt, .md, .pdf, max 5 MB)")}</label>
        <input class="input" id="upload-file" type="file" accept=".txt,.md,.text,.pdf" required />
        <span class="hint">${t("PDF text is extracted with pypdf. Scanned PDFs without a text layer are rejected.")}</span>
      </div>
      <div class="inline-fields">
        <div class="field">
          <label for="upload-title">${t("Title (optional)")}</label>
          <input class="input" id="upload-title" placeholder="${ui.escapeHtml(t("Defaults to the file name"))}" />
        </div>
        <div class="field">
          <label for="upload-category">${t("Category")}</label>
          ${categorySelectHtml("study_notes", "upload-category")}
        </div>
        <div class="field">
          <label for="upload-course">${t("Course")}</label>
          <input class="input" id="upload-course" maxlength="20" placeholder="CS320" />
        </div>
      </div>
      <div class="inline-fields">
        <div class="field">
          <label for="upload-due">${t("Due date (optional)")}</label>
          <input class="input" id="upload-due" type="date" />
        </div>
        <div class="field">
          <label for="upload-tags">${t("Tags")}</label>
          <input class="input" id="upload-tags" placeholder="revision, embeddings" />
        </div>
      </div>
      <div class="form-error notice err" id="upload-error" style="display:none"></div>
    </form>`;
}

export function openUploadForm() {
  const modal = ui.openModal(t("Upload a document"), uploadFormHtml(), {
    footer: `<button class="btn" type="button" data-close>${t("Cancel")}</button>
             <button class="btn primary" type="submit" form="upload-form">${t("Upload and index")}</button>`,
  });
  const form = modal.root.querySelector("#upload-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submit = modal.root.querySelector('[type="submit"][form="upload-form"]');
    const fileInput = modal.root.querySelector("#upload-file");
    if (!fileInput.files.length) {
      showError(modal, t("Choose a file first."));
      return;
    }
    ui.loadingButton(submit, true, "Uploading...");
    const data = new FormData();
    data.append("file", fileInput.files[0]);
    data.append("category", modal.root.querySelector("#upload-category").value);
    const title = modal.root.querySelector("#upload-title").value.trim();
    if (title) data.append("title", title);
    const course = modal.root.querySelector("#upload-course").value.trim();
    if (course) data.append("course", course);
    const due = modal.root.querySelector("#upload-due").value;
    if (due) data.append("due_date", due);
    const tags = modal.root.querySelector("#upload-tags").value.trim();
    if (tags) data.append("tags", tags);

    try {
      const saved = await api.uploadDocument(data);
      ui.toast(`Uploaded and indexed ${saved.doc_id}`, "success");
      modal.close();
      await refreshAfterChange();
    } catch (error) {
      showError(modal, error.message);
    } finally {
      ui.loadingButton(submit, false);
    }
  });
}

export async function openDocumentView(docId) {
  const modal = ui.openModal(`${t("Documents")} ${docId}`, '<div class="skeleton" style="height:120px"></div>', {
    wide: true,
    footer: `<button class="btn" type="button" data-close>${t("Close")}</button>`,
  });
  try {
    const doc = await api.getDocument(docId);
    const tags = (doc.tags || []).length
      ? doc.tags.map((tag) => `<span class="term">${ui.escapeHtml(tag)}</span>`).join("")
      : `<span class="muted small">${t("No tags")}</span>`;
    modal.body.innerHTML = `
      <div>
        <h2 style="margin:0 0 6px;font-size:18px;text-transform:none;letter-spacing:0;color:var(--text)">${ui.escapeHtml(doc.title)}</h2>
        <div class="row" style="gap:7px">
          ${ui.categoryBadge(doc.category)}
          ${doc.course ? `<span class="badge">${ui.escapeHtml(doc.course)}</span>` : ""}
          <span class="badge">${ui.escapeHtml(doc.doc_id)}</span>
          ${doc.due_date ? `<span class="badge amber">${t("Due {date}", { date: ui.fmtDate(doc.due_date) })}</span>` : ""}
          ${doc.source_filename ? `<span class="badge blue">${ui.escapeHtml(doc.source_filename)}</span>` : ""}
        </div>
        <div class="row small muted" style="margin-top:8px">
          <span>${doc.author ? t("Author: {name}", { name: ui.escapeHtml(doc.author) }) : t("No author recorded")}</span>
          <span>${t("Created: {date}", { date: ui.fmtDate(doc.created_at) })}</span>
          <span>${t("Indexed: {date}", { date: ui.fmtDateTime(doc.updated_at) })}</span>
        </div>
      </div>
      <div>${tags}</div>
      <div class="doc-full-body">${ui.escapeHtml(doc.body)}</div>`;
  } catch (error) {
    modal.body.innerHTML = `<div class="notice err">${ui.escapeHtml(error.message)}</div>`;
  }
  return modal;
}

async function refreshAfterChange() {
  if (context?.reloadMeta) await context.reloadMeta();
  await loadDocuments();
}

async function loadDocuments() {
  const host = document.getElementById("doc-list");
  if (!host) return;
  host.innerHTML = ui.skeletonList(3);
  try {
    const data = await api.listDocuments({
      search: state.search,
      category: state.category,
      limit: 300,
    });
    const count = document.getElementById("doc-count");
    if (count)
      count.textContent = t(data.count === 1 ? "{n} document" : "{n} documents", { n: data.count });
    if (!data.documents.length) {
      host.innerHTML = ui.emptyState(
        "No documents match this filter",
        state.search || state.category
          ? "Clear the filters, or add a document."
          : "Add your first document to start building the collection."
      );
      return;
    }
    host.innerHTML = `<div class="grid cols-2">${data.documents
      .map((doc) => documentCard(doc))
      .join("")}</div>`;
    host.querySelectorAll("[data-action]").forEach((button) => {
      button.addEventListener("click", () => handleAction(button));
    });
  } catch (error) {
    host.innerHTML = `<div class="notice err">${ui.escapeHtml(error.message)}</div>`;
  }
}

function documentCard(doc) {
  const due = doc.due_date
    ? `<span class="${ui.isOverdue(doc.due_date) ? "overdue" : ""}">${ui.fmtDate(doc.due_date)}</span>`
    : "";
  return `<article class="card doc-card">
      <div class="doc-meta">
        ${ui.categoryBadge(doc.category)}
        ${doc.course ? `<span class="badge">${ui.escapeHtml(doc.course)}</span>` : ""}
        <span class="badge">${ui.escapeHtml(doc.doc_id)}</span>
        ${due}
      </div>
      <h3 class="doc-title">${ui.escapeHtml(doc.title)}</h3>
      <p class="doc-body">${ui.escapeHtml(doc.body)}</p>
      <div class="doc-actions">
        <button class="btn small" data-action="view" data-id="${ui.escapeHtml(doc.doc_id)}">${t("View")}</button>
        <button class="btn small" data-action="edit" data-id="${ui.escapeHtml(doc.doc_id)}">${t("Edit")}</button>
        <button class="btn small danger" data-action="delete" data-id="${ui.escapeHtml(doc.doc_id)}" data-title="${ui.escapeHtml(doc.title)}">${t("Delete")}</button>
      </div>
    </article>`;
}

async function handleAction(button) {
  const id = button.dataset.id;
  if (button.dataset.action === "view") {
    await openDocumentView(id);
    return;
  }
  if (button.dataset.action === "edit") {
    try {
      const doc = await api.getDocument(id);
      openDocumentForm(doc);
    } catch (error) {
      ui.toast(error.message, "error");
    }
    return;
  }
  if (button.dataset.action === "delete") {
    const confirmed = await ui.confirmDialog({
      title: t("Delete {id}?", { id }),
      message: t("\"{title}\" will be removed from the database and from the search index. This cannot be undone.", {
        title: button.dataset.title,
      }),
      confirmLabel: "Delete document",
    });
    if (!confirmed) return;
    try {
      await api.deleteDocument(id);
      ui.toast(`Deleted ${id}`, "success");
      await refreshAfterChange();
    } catch (error) {
      ui.toast(error.message, "error");
    }
  }
}

export async function render(root, ctx) {
  context = ctx;
  root.innerHTML = `
    ${ui.pageHead(
      "Academic documents",
      "Everything you add here is indexed by the manual inverted index, BM25 and the semantic retriever. Uploads and edits re-index immediately.",
      `<button class="btn" id="upload-doc">${t("Upload file")}</button>
       <button class="btn primary" id="new-doc">${t("New document")}</button>`
    )}
    <div class="card" style="margin-bottom:16px">
      <div class="row">
        <input class="input" id="doc-filter" style="flex:1;min-width:200px" placeholder="${ui.escapeHtml(t("Filter by title or body text..."))}" value="${ui.escapeHtml(state.search)}" />
        <select class="select" id="doc-category-filter" style="width:220px">
          ${optionList(ctx.meta?.categories || [], state.category, { blank: true, blankLabel: t("All categories") })}
        </select>
        <span class="badge" id="doc-count">...</span>
      </div>
    </div>
    <div id="doc-list"></div>`;

  root.querySelector("#new-doc").addEventListener("click", () => openDocumentForm(null));
  root.querySelector("#upload-doc").addEventListener("click", () => openUploadForm());

  const searchInput = root.querySelector("#doc-filter");
  searchInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.search = searchInput.value.trim();
      loadDocuments();
    }, 260);
  });
  root.querySelector("#doc-category-filter").addEventListener("change", (event) => {
    state.category = event.target.value;
    loadDocuments();
  });

  await loadDocuments();
}
