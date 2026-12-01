// Community forum: posts and comments (LinkedIn-like study discussion).

import { api } from "../api.js?v=20261211";
import * as ui from "../ui.js?v=20261211";
import { t } from "../i18n.js?v=20261211";

let context = null;
let state = { course: "", q: "" };
let timer = null;

function fmtDate(value) {
  return ui.fmtDateTime ? ui.fmtDateTime(value) : value;
}

function postCard(post) {
  const attachment = post.attachment_name
    ? `<a class="badge blue" href="${ui.escapeHtml(api.communityAttachmentUrl(post.post_id))}" target="_blank" rel="noopener">${ui.escapeHtml(post.attachment_name)}</a>`
    : "";
  const course = post.course ? `<span class="badge">${ui.escapeHtml(post.course)}</span>` : "";
  return `<article class="card" style="margin-bottom:14px">
    <div class="row" style="justify-content:space-between;align-items:flex-start;gap:10px">
      <div style="flex:1">
        <h3 style="margin:0 0 6px;font-size:17px;text-transform:none;letter-spacing:0;color:var(--text)">${ui.escapeHtml(post.title)}</h3>
        <div class="row small muted" style="gap:8px;margin-bottom:8px">
          <span>${ui.escapeHtml(post.author_name || post.user_id)}</span>
          <span>·</span>
          <span>${ui.escapeHtml(fmtDate(post.created_at))}</span>
          ${course}
          ${attachment}
          <span class="badge">${post.comment_count || 0} ${t("comments")}</span>
        </div>
        <p style="margin:0;white-space:pre-wrap">${ui.escapeHtml(post.body)}</p>
      </div>
      <div class="toolbar" style="flex-shrink:0">
        <button class="btn small" data-action="view" data-id="${ui.escapeHtml(post.post_id)}">${t("Open")}</button>
        ${post.user_id === context?.user?.user_id ? `<button class="btn small danger" data-action="delete" data-id="${ui.escapeHtml(post.post_id)}">${t("Delete")}</button>` : ""}
      </div>
    </div>
  </article>`;
}

async function loadPosts() {
  const host = document.getElementById("community-list");
  if (!host) return;
  host.innerHTML = ui.skeletonList(3);
  try {
    const data = await api.communityPosts(state.course, state.q);
    if (!data.posts.length) {
      host.innerHTML = ui.emptyState(t("No posts yet"), t("Be the first to share a question or a file."));
      return;
    }
    host.innerHTML = data.posts.map(postCard).join("");
    host.querySelectorAll("[data-action]").forEach((btn) => {
      btn.addEventListener("click", () => handleAction(btn));
    });
  } catch (error) {
    host.innerHTML = `<div class="notice err">${ui.escapeHtml(error.message)}</div>`;
  }
}

async function handleAction(btn) {
  const id = btn.dataset.id;
  if (btn.dataset.action === "view") {
    await openPost(id);
    return;
  }
  if (btn.dataset.action === "delete") {
    const confirmed = await ui.confirmDialog({
      title: t("Delete post?"),
      message: t("This will remove the post and its comments."),
      confirmLabel: t("Delete"),
    });
    if (!confirmed) return;
    try {
      await api.communityDeletePost(id);
      ui.toast(t("Deleted"), "success");
      await loadPosts();
    } catch (error) {
      ui.toast(error.message, "error");
    }
  }
}

function newPostFormHtml() {
  return `
    <form id="post-form" class="modal-body" style="display:flex;flex-direction:column;gap:13px">
      <div class="field">
        <label>${t("Title")}</label>
        <input class="input" id="post-title" maxlength="200" required placeholder="${ui.escapeHtml(t("Question or topic"))}" />
      </div>
      <div class="field">
        <label>${t("Course (optional)")}</label>
        <input class="input" id="post-course" maxlength="20" placeholder="CS301" />
      </div>
      <div class="field">
        <label>${t("Message")}</label>
        <textarea class="textarea" id="post-body" rows="6" required placeholder="${ui.escapeHtml(t("Ask a question or share notes..."))}"></textarea>
      </div>
      <div class="field">
        <label>${t("Attachment (optional)")}</label>
        <input class="input" id="post-file" type="file" />
      </div>
      <div class="form-error notice err" id="post-error" style="display:none"></div>
    </form>`;
}

export function openNewPostForm(onSaved) {
  const modal = ui.openModal(t("New post"), newPostFormHtml(), {
    wide: true,
    footer: `<button class="btn" type="button" data-close>${t("Cancel")}</button>
             <button class="btn primary" type="submit" form="post-form">${t("Post")}</button>`,
  });
  const form = modal.root.querySelector("#post-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submit = modal.root.querySelector('[type="submit"][form="post-form"]');
    ui.loadingButton(submit, true, "Posting...");
    const data = new FormData();
    data.append("title", modal.root.querySelector("#post-title").value.trim());
    data.append("body", modal.root.querySelector("#post-body").value.trim());
    const course = modal.root.querySelector("#post-course").value.trim();
    if (course) data.append("course", course);
    const fileInput = modal.root.querySelector("#post-file");
    if (fileInput.files.length) data.append("file", fileInput.files[0]);
    try {
      await api.communityCreatePost(data);
      ui.toast(t("Posted"), "success");
      modal.close();
      if (onSaved) await onSaved();
      else await loadPosts();
    } catch (error) {
      const box = modal.root.querySelector("#post-error");
      if (box) { box.textContent = error.message; box.style.display = "block"; }
      ui.toast(error.message, "error");
    } finally {
      ui.loadingButton(submit, false);
    }
  });
}

async function openPost(postId) {
  const modal = ui.openModal(t("Post"), '<div class="skeleton" style="height:120px"></div>', {
    wide: true,
    footer: `<button class="btn" type="button" data-close>${t("Close")}</button>`,
  });
  try {
    const data = await api.communityPost(postId);
    const post = data.post;
    const attachment = post.attachment_name
      ? `<a class="btn small" href="${ui.escapeHtml(api.communityAttachmentUrl(post.post_id))}" target="_blank" rel="noopener">${ui.escapeHtml(post.attachment_name)}</a>`
      : "";
    const commentsHtml = (data.comments || [])
      .map(
        (c) => {
          const cattach = c.attachment_name
            ? `<a class="badge blue" href="${ui.escapeHtml(api.communityCommentAttachmentUrl(c.comment_id))}" target="_blank" rel="noopener" style="margin-top:6px;display:inline-block">${ui.escapeHtml(c.attachment_name)}</a>`
            : "";
          return `<div class="card" style="margin-bottom:8px">
          <div class="row small muted" style="gap:8px;margin-bottom:4px">
            <strong>${ui.escapeHtml(c.author_name || c.user_id)}</strong>
            <span>·</span>
            <span>${ui.escapeHtml(fmtDate(c.created_at))}</span>
            ${c.user_id === context?.user?.user_id ? `<button class="btn small danger" data-del-comment="${ui.escapeHtml(c.comment_id)}">${t("Delete")}</button>` : ""}
          </div>
          <p style="margin:0;white-space:pre-wrap">${ui.escapeHtml(c.body)}</p>
          ${cattach}
        </div>`;
        }
      )
      .join("");
    modal.body.innerHTML = `
      <h2 style="margin:0 0 6px;font-size:18px;text-transform:none;letter-spacing:0;color:var(--text)">${ui.escapeHtml(post.title)}</h2>
      <div class="row small muted" style="gap:8px;margin-bottom:10px">
        <span>${ui.escapeHtml(post.author_name || post.user_id)}</span>
        <span>·</span>
        <span>${ui.escapeHtml(fmtDate(post.created_at))}</span>
        ${post.course ? `<span class="badge">${ui.escapeHtml(post.course)}</span>` : ""}
        ${attachment}
      </div>
      <p style="white-space:pre-wrap;margin-bottom:16px">${ui.escapeHtml(post.body)}</p>
      <h3 style="font-size:15px;margin:0 0 8px">${t("Comments")}</h3>
      <div id="comments-list">${commentsHtml || `<div class="muted small">${t("No comments yet.")}</div>`}</div>
      <div class="row" style="margin-top:10px;gap:8px;flex-wrap:wrap">
        <input class="input" id="comment-input" style="flex:1;min-width:180px" placeholder="${ui.escapeHtml(t("Write a comment..."))}" />
        <input class="input" id="comment-file" type="file" style="max-width:220px" />
        <button class="btn primary" id="comment-submit">${t("Send")}</button>
      </div>`;
    modal.body.querySelectorAll("[data-del-comment]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await api.communityDeleteComment(btn.dataset.delComment);
          ui.toast(t("Deleted"), "success");
          modal.close();
          await openPost(postId);
          await loadPosts();
        } catch (error) {
          ui.toast(error.message, "error");
        }
      });
    });
    const submitBtn = modal.body.querySelector("#comment-submit");
    submitBtn.addEventListener("click", async () => {
      const input = modal.body.querySelector("#comment-input");
      const fileInput = modal.body.querySelector("#comment-file");
      const text = input.value.trim();
      if (!text && !(fileInput && fileInput.files.length)) return;
      ui.loadingButton(submitBtn, true, "...");
      try {
        const data = new FormData();
        data.append("body", text || "");
        if (fileInput && fileInput.files.length) data.append("file", fileInput.files[0]);
        await api.communityAddComment(postId, data);
        input.value = "";
        if (fileInput) fileInput.value = "";
        modal.close();
        await openPost(postId);
        await loadPosts();
      } catch (error) {
        ui.toast(error.message, "error");
      } finally {
        ui.loadingButton(submitBtn, false);
      }
    });
  } catch (error) {
    modal.body.innerHTML = `<div class="notice err">${ui.escapeHtml(error.message)}</div>`;
  }
}

export async function render(root, ctx) {
  context = ctx;
  root.innerHTML = `
    ${ui.pageHead(
      t("Community"),
      t("Share questions, topics and files with other students and discuss together."),
      `<button class="btn primary" id="new-post">${t("New post")}</button>`
    )}
    <div class="card" style="margin-bottom:16px">
      <div class="row">
        <input class="input" id="community-q" style="flex:1;min-width:200px" placeholder="${ui.escapeHtml(t("Search posts..."))}" value="${ui.escapeHtml(state.q)}" />
        <input class="input" id="community-course" style="width:160px" placeholder="${ui.escapeHtml(t("Course"))}" value="${ui.escapeHtml(state.course)}" />
        <button class="btn small" id="community-search-btn">${t("Search")}</button>
      </div>
    </div>
    <div id="community-list"></div>`;
  root.querySelector("#new-post").addEventListener("click", () => openNewPostForm(loadPosts));
  root.querySelector("#community-search-btn").addEventListener("click", () => {
    state.q = root.querySelector("#community-q").value.trim();
    state.course = root.querySelector("#community-course").value.trim();
    loadPosts();
  });
  root.querySelector("#community-q").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      state.q = e.target.value.trim();
      state.course = root.querySelector("#community-course").value.trim();
      loadPosts();
    }
  });
  await loadPosts();
}
