// Account page: picture, username, bio, email verification and password.

import { api } from "../api.js?v=20261211";
import * as ui from "../ui.js?v=20261211";
import { getLocale, setLocale, t } from "../i18n.js?v=20261211";

let ctxRef = null;

function initials(user) {
  const source = (user?.name || user?.email || "?").trim();
  return source.slice(0, 1).toUpperCase();
}

function avatarHtml(user, size = 84) {
  if (user?.avatar_path) {
    return `<img class="avatar" src="${api.avatarUrl(user.user_id)}?v=${encodeURIComponent(user.avatar_path)}"
              alt="" width="${size}" height="${size}" style="width:${size}px;height:${size}px" />`;
  }
  return `<div class="avatar avatar-fallback" style="width:${size}px;height:${size}px;font-size:${size / 2.6}px">${ui.escapeHtml(
    initials(user)
  )}</div>`;
}

export function avatarFor(user, size = 36) {
  return avatarHtml(user, size);
}

export async function render(root, ctx) {
  ctxRef = ctx;
  let user = ctx.user;
  try {
    user = (await api.me()).user;
    ctx.user = user;
  } catch {
    /* keep the cached copy */
  }

  const verified = user.email_verified
    ? `<span class="badge green">${ui.escapeHtml(t("Verified"))}</span>`
    : `<span class="badge amber">${ui.escapeHtml(t("Not verified"))}</span>`;
  const adminLink =
    user.role === "admin" || user.role === "owner"
      ? `<a class="btn small" href="/admin" target="_blank" rel="noopener">${ui.escapeHtml(t("Open the admin site"))}</a>`
      : "";

  root.innerHTML = `
    ${ui.pageHead(t("Your account"), ui.escapeHtml(t("Your name, picture and username are shown to you only.")), adminLink)}
    <div class="grid cols-2">
      <div class="card">
        <h2>${ui.escapeHtml(t("Profile"))}</h2>
        <div class="profile-head">
          ${avatarHtml(user)}
          <div>
            <div class="profile-name">${ui.escapeHtml(user.name)}</div>
            <div class="muted small">@${ui.escapeHtml(user.username || t("no username yet"))}</div>
            <div style="margin-top:8px">${verified}</div>
          </div>
        </div>
        <div class="avatar-actions">
          <label class="btn small" for="avatar-input">${ui.escapeHtml(t("Change picture"))}</label>
          <input id="avatar-input" type="file" accept="image/png,image/jpeg,image/webp,image/gif" hidden />
          ${user.avatar_path ? `<button class="btn small ghost" id="avatar-remove" type="button">${ui.escapeHtml(t("Remove picture"))}</button>` : ""}
        </div>

        <form id="profile-form" class="auth-form" style="margin-top:14px">
          <div class="field">
            <label for="profile-name">${ui.escapeHtml(t("Display name"))}</label>
            <input class="input" id="profile-name" maxlength="80" value="${ui.escapeHtml(user.name)}" />
          </div>
          <div class="field">
            <label for="profile-username">${ui.escapeHtml(t("Username"))}</label>
            <input class="input" id="profile-username" maxlength="24" value="${ui.escapeHtml(user.username || "")}"
                   placeholder="66x3" ${user.username ? "readonly disabled" : ""} />
            <div class="hint">${ui.escapeHtml(
              user.username
                ? t("Your username is permanent. Ask a site administrator to change it.")
                : t("At least 3 characters: letters, numbers, dot or underscore. Must be unique.")
            )}</div>
          </div>
          <div class="field">
            <label for="profile-bio">${ui.escapeHtml(t("Bio"))}</label>
            <textarea class="input" id="profile-bio" rows="3" maxlength="500"
                      placeholder="${ui.escapeHtml(t("A short line about you and your courses"))}">${ui.escapeHtml(user.bio || "")}</textarea>
          </div>
          <div class="notice err" id="profile-error" style="display:none"></div>
          <button class="btn primary" type="submit">${ui.escapeHtml(t("Save changes"))}</button>
        </form>
      </div>

      <div>
        <div class="card">
          <h2>${ui.escapeHtml(t("Sign-in details"))}</h2>
          <div class="kv"><span>${ui.escapeHtml(t("Email"))}</span><strong>${ui.escapeHtml(user.email)}</strong></div>
          <div class="kv"><span>${ui.escapeHtml(t("Status"))}</span>${verified}</div>
          ${
            user.email_verified
              ? ""
              : `<p class="small muted">${ui.escapeHtml(t("Verify your email so you can reset your password if you forget it."))}</p>
                 <button class="btn small" id="resend-verify" type="button">${ui.escapeHtml(t("Send the verification link"))}</button>
                 <div id="verify-result" class="small" style="margin-top:8px"></div>`
          }
        </div>

        <div class="card" style="margin-top:16px">
          <h2>${ui.escapeHtml(t("Change password"))}</h2>
          <form id="password-form" class="auth-form">
            <div class="field">
              <label for="current-password">${ui.escapeHtml(t("Current password"))}</label>
              <input class="input" id="current-password" type="password" autocomplete="current-password" required />
            </div>
            <div class="field">
              <label for="new-password">${ui.escapeHtml(t("New password"))}</label>
              <input class="input" id="new-password" type="password" minlength="8" autocomplete="new-password" required />
            </div>
            <div class="notice err" id="password-error" style="display:none"></div>
            <button class="btn" type="submit">${ui.escapeHtml(t("Update password"))}</button>
          </form>
        </div>

        <div class="card" style="margin-top:16px">
          <h2>${ui.escapeHtml(t("Preferences"))}</h2>
          <div class="kv">
            <span>${ui.escapeHtml(t("Language"))}</span>
            <button class="btn small" id="account-lang" type="button">
              ${getLocale() === "ar" ? "English" : "العربية"}
            </button>
          </div>
        </div>
      </div>
    </div>`;

  const errorBox = (id, message) => {
    const box = root.querySelector(`#${id}`);
    if (!box) return;
    box.textContent = message || "";
    box.style.display = message ? "block" : "none";
  };

  root.querySelector("#account-lang").addEventListener("click", () => {
    setLocale(getLocale() === "ar" ? "en" : "ar");
    render(root, ctx);
  });

  root.querySelector("#avatar-input").addEventListener("change", async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    try {
      const data = await api.uploadAvatar(form);
      ctx.user = data.user;
      ui.toast(t("Picture updated"), "success");
      await render(root, ctx);
    } catch (error) {
      ui.toast(error.message, "error");
    }
  });

  root.querySelector("#avatar-remove")?.addEventListener("click", async () => {
    try {
      const data = await api.deleteAvatar();
      ctx.user = data.user;
      await render(root, ctx);
    } catch (error) {
      ui.toast(error.message, "error");
    }
  });

  root.querySelector("#profile-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    errorBox("profile-error", "");
    const button = event.target.querySelector("button[type=submit]");
    ui.loadingButton(button, true, t("Saving..."));
    try {
      const changes = {
        name: root.querySelector("#profile-name").value.trim(),
        bio: root.querySelector("#profile-bio").value,
      };
      // A username can only be chosen once; later edits belong to an admin.
      if (!user.username) changes.username = root.querySelector("#profile-username").value.trim();
      const data = await api.updateAccount(changes);
      ctx.user = data.user;
      ui.toast(t("Saved"), "success");
      ctxReloadMeta();
      await render(root, ctx);
    } catch (error) {
      errorBox("profile-error", error.message);
    } finally {
      ui.loadingButton(button, false);
    }
  });

  root.querySelector("#password-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    errorBox("password-error", "");
    const button = event.target.querySelector("button[type=submit]");
    ui.loadingButton(button, true, t("Updating..."));
    try {
      await api.changePassword({
        current_password: root.querySelector("#current-password").value,
        new_password: root.querySelector("#new-password").value,
      });
      ui.toast(t("Password updated. Sign in again."), "success");
      window.setTimeout(() => window.location.reload(), 900);
    } catch (error) {
      errorBox("password-error", error.message);
    } finally {
      ui.loadingButton(button, false);
    }
  });

  root.querySelector("#resend-verify")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    ui.loadingButton(button, true, t("Sending..."));
    try {
      const data = await api.resendVerification();
      const result = root.querySelector("#verify-result");
      const link = data.verification?.link;
      result.innerHTML = link
        ? `<a href="${ui.escapeHtml(link)}">${ui.escapeHtml(t("Open the verification link"))}</a>`
        : ui.escapeHtml(t("Sent. Check your inbox."));
    } catch (error) {
      ui.toast(error.message, "error");
    } finally {
      ui.loadingButton(button, false);
    }
  });
}

function ctxReloadMeta() {
  ctxRef?.reloadMeta?.();
}
