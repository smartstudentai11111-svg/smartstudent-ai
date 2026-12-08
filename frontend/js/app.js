// Application bootstrap: session guard, hash routing, language, live status.

import { api } from "./api.js?v=20261211";
import * as ui from "./ui.js?v=20261211";
import {
  applyDocumentLocale,
  applyTranslations,
  getLocale,
  setLocale,
  storedLocale,
  t,
} from "./i18n.js?v=20261211";
import * as dashboard from "./views/dashboard.js?v=20261211";
import * as search from "./views/search.js?v=20261211";
import * as assistant from "./views/assistant.js?v=20261211";
import * as community from "./views/community.js?v=20261211";
import * as documents from "./views/documents.js?v=20261211";
import * as tasks from "./views/tasks.js?v=20261211";
import * as research from "./views/research.js?v=20261211";
import * as auth from "./views/auth.js?v=20261211";
import * as account from "./views/account.js?v=20261211";

const views = { dashboard, search, assistant, documents, tasks, research, account, community };
const TITLES = {
  dashboard: "Dashboard",
  search: "Smart search",
  assistant: "AI assistant",
  documents: "Documents",
  community: "Community",
  tasks: "Tasks",
  research: "Research",
  account: "Your account",
};

const ctx = {
  user: null,
  meta: null,
  system: null,
  async reloadMeta() {
    try {
      ctx.meta = await api.meta();
      ctx.system = await api.systemInfo();
      updateStatus();
    } catch (error) {
      if (error.message && error.message.includes("401")) return;
      ui.toast(t("Could not refresh metadata: {message}", { message: error.message }), "error");
    }
  },
};

function currentView() {
  const name = window.location.hash.replace(/^#\//, "").split("?")[0];
  return views[name] ? name : "dashboard";
}

function shell() {
  return document.querySelector(".app");
}

// The study links belong to the primary account only; everyone else never sees
// the entry point in the sidebar.
function updateOwnerNav(user) {
  const item = document.querySelector("[data-owner-only]");
  if (!item) return;
  item.style.display = user?.role === "owner" ? "" : "none";
}

function updateAccountBox() {
  const name = document.getElementById("account-name");
  const email = document.getElementById("account-email");
  if (name) name.textContent = ctx.user?.name || "";
  if (email) email.textContent = ctx.user?.email || "";
}

function updateLanguageButton() {
  const button = document.getElementById("lang-toggle");
  if (button) button.textContent = getLocale() === "ar" ? "English" : "العربية";
  const html = document.documentElement;
  html.lang = getLocale();
  html.dir = getLocale() === "ar" ? "rtl" : "ltr";
}

async function render() {
  if (shell()?.classList.contains("auth-mode")) return;
  const name = currentView();
  const root = document.getElementById("view");
  if (!root) return;

  document.querySelectorAll(".nav-item").forEach((item) => {
    const active = item.dataset.view === name;
    item.classList.toggle("active", active);
    if (active) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  });
  document.title = `${t(TITLES[name])} | ${t("SmartStudent AI")}`;

  root.innerHTML = ui.skeletonList(4);
  try {
    await views[name].render(root, ctx);
  } catch (error) {
    console.error(error);
    root.innerHTML = `<div class="notice err">
        <strong>${ui.escapeHtml(t("This view failed to render."))}</strong>
        <div class="small" style="margin-top:4px">${ui.escapeHtml(error.message)}</div>
      </div>`;
  }
  if (window.scrollY > 0) window.scrollTo({ top: 0, behavior: "instant" });
}

function updateStatus() {
  const semantic = ctx.system?.engine?.semantic;
  const index = ctx.system?.engine?.index;
  const dot = document.getElementById("semantic-dot");
  const label = document.getElementById("semantic-status");
  const indexLabel = document.getElementById("index-status");
  if (!semantic || !dot || !label) return;

  if (semantic.status === "ready") {
    dot.className = "dot green";
    label.textContent = t("Semantic index ready");
  } else if (semantic.status === "unavailable") {
    dot.className = "dot red";
    label.textContent = t("Semantic unavailable");
    label.title = semantic.error || "";
  } else {
    dot.className = "dot amber";
    label.textContent = t("Loading embedding model...");
  }
  if (index && indexLabel) {
    indexLabel.textContent = `${index.documents} · ${index.vocabulary_terms.toLocaleString()}`;
  }
}

async function pollWarmup(attempt = 0) {
  if (!ctx.system) return;
  const status = ctx.system.engine?.semantic?.status;
  if (status !== "not_loaded" || attempt > 20) return;
  await new Promise((resolve) => setTimeout(resolve, 3000));
  try {
    ctx.system = await api.systemInfo();
    updateStatus();
    if (ctx.system.engine?.semantic?.status === "not_loaded") pollWarmup(attempt + 1);
  } catch {
    // The status strip is non-critical; request errors surface on the views.
  }
}

function tokenRoute() {
  const match = (window.location.hash || "").match(/^#\/(reset|verify)\?token=([^&]+)/);
  return match ? { mode: match[1], token: decodeURIComponent(match[2]) } : null;
}

function renderBanner() {
  const host = document.getElementById("app-banner");
  if (!host) return;
  if (!ctx.user || ctx.user.email_verified) {
    host.hidden = true;
    host.innerHTML = "";
    return;
  }
  const link = sessionStorage.getItem("smartstudent:verifyLink");
  sessionStorage.removeItem("smartstudent:verifyLink");
  host.hidden = false;
  host.innerHTML = `<div class="app-banner-inner">
      <span>${ui.escapeHtml(t("Verify your email so you can recover your account."))}</span>
      ${link ? `<a class="btn small" href="${ui.escapeHtml(link)}">${ui.escapeHtml(t("Open the verification link"))}</a>` : ""}
      <button class="btn small ghost" id="banner-resend" type="button">${ui.escapeHtml(t("Send the link again"))}</button>
      <button class="icon-btn" id="banner-close" type="button" aria-label="${ui.escapeHtml(t("Dismiss"))}">&times;</button>
    </div>`;
  host.querySelector("#banner-close")?.addEventListener("click", () => {
    host.hidden = true;
  });
  host.querySelector("#banner-resend")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    ui.loadingButton(button, true, t("Sending..."));
    try {
      const data = await api.resendVerification();
      const fresh = data.verification?.link;
      if (fresh) {
        const anchor = document.createElement("a");
        anchor.className = "btn small";
        anchor.href = fresh;
        anchor.textContent = t("Open the verification link");
        button.replaceWith(anchor);
      } else {
        ui.toast(t("Sent. Check your inbox."), "success");
        ui.loadingButton(button, false);
      }
    } catch (error) {
      ui.toast(error.message, "error");
      ui.loadingButton(button, false);
    }
  });
}

async function startApp(user) {
  ctx.user = user;
  if (user?.locale && user.locale !== getLocale()) {
    setLocale(user.locale, { notify: false });
  }
  applyDocumentLocale();
  applyTranslations();
  updateLanguageButton();
  updateAccountBox();
  updateOwnerNav(user);
  renderBanner();
  shell()?.classList.remove("auth-mode");

  const info = await api.systemInfo().catch(() => null);
  if (info) {
    ctx.system = info;
    updateStatus();
    pollWarmup();
  }
  await ctx.reloadMeta();
  await render();
}

function showAuth(nextMode, nextToken) {
  const root = document.getElementById("view");
  updateOwnerNav(null);
  shell()?.classList.add("auth-mode");
  document.title = `${t("Sign in")} | ${t("SmartStudent AI")}`;
  applyTranslations();
  auth.resetAuthMode();
  if (nextMode && nextMode !== "login") auth.setAuthMode(nextMode, nextToken || "");
  auth.render(root, {
    onSignedIn: async (user) => {
      window.location.hash = "#/dashboard";
      await startApp(user);
    },
    onVerified: async () => {
      try {
        const data = await api.me();
        window.location.hash = "#/dashboard";
        await startApp(data.user);
        ui.toast(t("Your email is verified. Thank you!"), "success");
      } catch {
        showAuth();
      }
    },
  });
}

async function toggleLanguage() {
  const next = getLocale() === "ar" ? "en" : "ar";
  setLocale(next);
  applyTranslations();
  updateLanguageButton();
  updateStatus();
  if (ctx.user) {
    ctx.user = { ...ctx.user, locale: next };
    api.updateAccount({ locale: next }).catch(() => {});
    await render();
  } else {
    showAuth();
  }
}

async function signOut() {
  try {
    await api.logout();
  } catch {
    // Signing out locally is enough even if the request failed.
  }
  ctx.user = null;
  ctx.meta = null;
  ctx.system = null;
  showAuth();
}

async function bootstrap() {
  setLocale(storedLocale(), { notify: false });
  applyDocumentLocale();
  applyTranslations();
  updateLanguageButton();

  document.getElementById("lang-toggle")?.addEventListener("click", toggleLanguage);
  document.getElementById("logout")?.addEventListener("click", signOut);
  window.addEventListener("app:unauthorized", () => {
    if (ctx.user) ui.toast(t("Your session expired. Please sign in again."), "error");
    showAuth();
  });

  if (!window.location.hash) window.location.hash = "#/dashboard";

  const route = tokenRoute();
  if (route) {
    showAuth(route.mode, route.token);
    return;
  }

  try {
    const data = await api.me();
    await startApp(data.user);
  } catch {
    showAuth();
  }

  window.addEventListener("hashchange", () => {
    const next = tokenRoute();
    if (next) {
      showAuth(next.mode, next.token);
      return;
    }
    if (ctx.user) render();
  });
}

bootstrap();
