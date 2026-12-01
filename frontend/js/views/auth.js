// Sign in, sign up, Google, email verification and password reset.

import { api } from "../api.js?v=20261211";
import * as ui from "../ui.js?v=20261211";
import { getLocale, setLocale, t } from "../i18n.js?v=20261211";

let mode = "login";
let token = "";
let config = null;
let ctxRoot = null;
let ctxOptions = null;

export function resetAuthMode() {
  mode = "login";
  token = "";
}

export function setAuthMode(next, nextToken = "") {
  mode = next;
  token = nextToken;
}

function fieldError(id, message) {
  const box = document.getElementById(id);
  if (!box) return;
  box.textContent = message || "";
  box.style.display = message ? "block" : "none";
}

function brandHeader() {
  return `<div class="auth-brand">
      <div class="brand-mark" aria-hidden="true"><img src="/assets/logo-mark.webp?v=20261208" alt="" /></div>
      <div>
        <strong>${ui.escapeHtml(t("SmartStudent AI"))}</strong>
        <span>${ui.escapeHtml(t("Retrieval-first study workspace"))}</span>
      </div>
      <span class="spacer"></span>
      <button class="btn ghost small" id="auth-lang" type="button">
        ${getLocale() === "ar" ? "English" : "العربية"}
      </button>
    </div>`;
}

function googleSlot() {
  if (!config?.google_client_id) return "";
  return `<div class="auth-divider"><span>${ui.escapeHtml(t("or"))}</span></div>
    <div id="google-slot" class="google-slot"></div>`;
}

function loginForm(demo) {
  const isLogin = mode === "login";
  return `
    <h1>${ui.escapeHtml(isLogin ? t("Welcome back") : t("Create your account"))}</h1>
    <p class="auth-sub">${ui.escapeHtml(
      isLogin ? t("Sign in to your study workspace") : t("A private workspace for your own courses and materials")
    )}</p>

    <div class="method-tabs auth-tabs" role="tablist">
      <button class="method-tab ${isLogin ? "active" : ""}" data-mode="login" type="button" role="tab"
              aria-selected="${isLogin}">${ui.escapeHtml(t("Sign in"))}</button>
      <button class="method-tab ${isLogin ? "" : "active"}" data-mode="register" type="button" role="tab"
              aria-selected="${!isLogin}">${ui.escapeHtml(t("Sign up"))}</button>
    </div>

    <form id="auth-form" class="auth-form" autocomplete="on">
      ${
        isLogin
          ? ""
          : `<div class="field">
               <label for="auth-name">${ui.escapeHtml(t("Full name"))}</label>
               <input class="input" id="auth-name" name="name" maxlength="80" required
                      placeholder="${ui.escapeHtml(t("Your name"))}" />
             </div>`
      }
      <div class="field">
        <label for="auth-email">${ui.escapeHtml(t("Email"))}</label>
        <input class="input" id="auth-email" name="email" type="email" maxlength="200" required
               autocomplete="email" placeholder="${ui.escapeHtml(t("you@university.edu"))}" />
      </div>
      <div class="field">
        <label for="auth-password">${ui.escapeHtml(t("Password"))}</label>
        <input class="input" id="auth-password" name="password" type="password" required
               minlength="${isLogin ? 1 : 8}" autocomplete="${isLogin ? "current-password" : "new-password"}"
               placeholder="${ui.escapeHtml(isLogin ? "" : t("At least 8 characters"))}" />
        ${
          isLogin
            ? `<div style="text-align:end;margin-top:6px">
                 <button class="link-btn" type="button" data-mode="forgot">${ui.escapeHtml(t("Forgot your password?"))}</button>
               </div>`
            : ""
        }
      </div>
      <div class="notice err" id="auth-error" style="display:none"></div>
      <button class="btn primary auth-submit" id="auth-submit" type="submit">
        ${ui.escapeHtml(isLogin ? t("Sign in") : t("Create your account"))}
      </button>
    </form>

    ${googleSlot()}

    <div class="auth-foot">
      ${
        isLogin
          ? `<span class="small muted">${ui.escapeHtml(t("New here?"))}</span>
             <button class="btn ghost small" data-mode="register" type="button">${ui.escapeHtml(t("Sign up"))}</button>`
          : `<span class="small muted">${ui.escapeHtml(t("Already have an account?"))}</span>
             <button class="btn ghost small" data-mode="login" type="button">${ui.escapeHtml(t("Sign in"))}</button>`
      }
    </div>

    ${
      demo?.available
        ? `<div class="auth-demo">
             <div class="small muted">${ui.escapeHtml(t("Demo account"))}: ${ui.escapeHtml(demo.email)} / ${ui.escapeHtml(demo.password)}</div>
             <button class="btn small" id="auth-demo" type="button">${ui.escapeHtml(t("Try the demo account"))}</button>
           </div>`
        : ""
    }
    <div class="small muted auth-note">${ui.escapeHtml(t("Each account has its own documents, tasks and search history."))}</div>`;
}

function forgotForm() {
  return `
    <h1>${ui.escapeHtml(t("Reset your password"))}</h1>
    <p class="auth-sub">${ui.escapeHtml(t("Enter the email on your account and we will send a reset link."))}</p>
    <form id="forgot-form" class="auth-form">
      <div class="field">
        <label for="forgot-email">${ui.escapeHtml(t("Email"))}</label>
        <input class="input" id="forgot-email" type="email" required autocomplete="email"
               placeholder="${ui.escapeHtml(t("you@university.edu"))}" />
      </div>
      <div class="notice err" id="forgot-error" style="display:none"></div>
      <div class="notice ok" id="forgot-ok" style="display:none"></div>
      <button class="btn primary auth-submit" type="submit">${ui.escapeHtml(t("Send the reset link"))}</button>
    </form>
    <div class="auth-foot">
      <button class="btn ghost small" data-mode="login" type="button">${ui.escapeHtml(t("Back to sign in"))}</button>
    </div>`;
}

function resetForm() {
  return `
    <h1>${ui.escapeHtml(t("Choose a new password"))}</h1>
    <p class="auth-sub">${ui.escapeHtml(t("Your reset link works once and then expires."))}</p>
    <form id="reset-form" class="auth-form">
      <div class="field">
        <label for="reset-password">${ui.escapeHtml(t("New password"))}</label>
        <input class="input" id="reset-password" type="password" minlength="8" required autocomplete="new-password" />
      </div>
      <div class="field">
        <label for="reset-confirm">${ui.escapeHtml(t("Confirm the new password"))}</label>
        <input class="input" id="reset-confirm" type="password" minlength="8" required autocomplete="new-password" />
      </div>
      <div class="notice err" id="reset-error" style="display:none"></div>
      <button class="btn primary auth-submit" type="submit">${ui.escapeHtml(t("Save the new password"))}</button>
    </form>
    <div class="auth-foot">
      <button class="btn ghost small" data-mode="login" type="button">${ui.escapeHtml(t("Back to sign in"))}</button>
    </div>`;
}

function verifyForm() {
  return `
    <h1>${ui.escapeHtml(t("Email verification"))}</h1>
    <p class="auth-sub" id="verify-message">${ui.escapeHtml(t("Checking your link..."))}</p>
    <div class="notice err" id="verify-error" style="display:none"></div>
    <div class="auth-foot">
      <button class="btn primary small" data-mode="login" type="button">${ui.escapeHtml(t("Continue to sign in"))}</button>
    </div>`;
}

function cardHtml(demo) {
  const body =
    mode === "forgot" ? forgotForm() : mode === "reset" ? resetForm() : mode === "verify" ? verifyForm() : loginForm(demo);
  return `<div class="auth-wrap"><div class="auth-card">${brandHeader()}${body}</div></div>`;
}

function loadGoogle(clientId, onCredential) {
  return new Promise((resolve) => {
    const init = () => {
      try {
        window.google.accounts.id.initialize({
          client_id: clientId,
          callback: (response) => onCredential(response.credential),
          ux_mode: "popup",
          auto_select: false,
        });
        resolve(true);
      } catch {
        resolve(false);
      }
    };
    if (window.google?.accounts?.id) {
      init();
      return;
    }
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = init;
    script.onerror = () => resolve(false);
    document.head.appendChild(script);
  });
}

export async function render(root, options) {
  ctxRoot = root;
  ctxOptions = options;
  if (!config) {
    try {
      config = await api.authConfig();
    } catch {
      config = { google_client_id: null };
    }
  }
  let demo = null;
  try {
    demo = await api.demoAccount();
  } catch {
    demo = null;
  }

  root.innerHTML = cardHtml(demo);
  document.querySelector(".app")?.classList.add("auth-mode");

  root.querySelector("#auth-lang")?.addEventListener("click", () => {
    setLocale(getLocale() === "ar" ? "en" : "ar");
    render(root, options);
  });
  root.querySelectorAll("[data-mode]").forEach((button) => {
    button.addEventListener("click", () => {
      mode = button.dataset.mode;
      token = "";
      render(root, options);
    });
  });

  const signIn = async (payload) => {
    const data = await api.login(payload);
    if (data.user?.locale) setLocale(data.user.locale, { notify: false });
    await options.onSignedIn(data.user);
  };

  if (mode === "login" || mode === "register") {
    const submit = async (email, password, name) => {
      const button = document.getElementById("auth-submit");
      ui.loadingButton(button, true, mode === "login" ? t("Signing in...") : t("Creating account..."));
      fieldError("auth-error", "");
      try {
        if (mode === "login") {
          await signIn({ email, password });
        } else {
          const data = await api.register({ name, email, password, locale: getLocale() });
          const link = data.verification?.link;
          if (link) sessionStorage.setItem("smartstudent:verifyLink", link);
          await options.onSignedIn(data.user);
        }
      } catch (error) {
        fieldError("auth-error", error.message);
      } finally {
        ui.loadingButton(button, false);
      }
    };

    root.querySelector("#auth-form").addEventListener("submit", (event) => {
      event.preventDefault();
      submit(
        root.querySelector("#auth-email").value.trim(),
        root.querySelector("#auth-password").value,
        root.querySelector("#auth-name")?.value.trim() || ""
      );
    });

    const demoButton = root.querySelector("#auth-demo");
    if (demoButton) {
      demoButton.addEventListener("click", () => {
        root.querySelector("#auth-email").value = demo.email;
        root.querySelector("#auth-password").value = demo.password;
        submit(demo.email, demo.password);
      });
    }

    root.querySelector("#auth-email")?.focus();
  }

  if (mode === "forgot") {
    root.querySelector("#forgot-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = event.target.querySelector("button[type=submit]");
      ui.loadingButton(button, true, t("Sending..."));
      fieldError("forgot-error", "");
      try {
        const data = await api.forgotPassword({ email: root.querySelector("#forgot-email").value.trim() });
        const ok = root.querySelector("#forgot-ok");
        const link = data.delivery?.link;
        ok.innerHTML = link
          ? `${ui.escapeHtml(t("No email service is configured, so use this link:"))}
             <a href="${ui.escapeHtml(link)}">${ui.escapeHtml(t("Open the reset link"))}</a>`
          : ui.escapeHtml(t("If that address has an account, the reset link is on its way."));
        ok.style.display = "block";
        if (data.delivery?.provider === "error") {
          fieldError("forgot-error", data.delivery.error || t("The email could not be sent."));
        }
      } catch (error) {
        fieldError("forgot-error", error.message);
      } finally {
        ui.loadingButton(button, false);
      }
    });
    root.querySelector("#forgot-email").focus();
  }

  if (mode === "reset") {
    root.querySelector("#reset-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const password = root.querySelector("#reset-password").value;
      const confirm = root.querySelector("#reset-confirm").value;
      fieldError("reset-error", "");
      if (password !== confirm) {
        fieldError("reset-error", t("The two passwords do not match."));
        return;
      }
      const button = event.target.querySelector("button[type=submit]");
      ui.loadingButton(button, true, t("Saving..."));
      try {
        const data = await api.resetPassword({ token, password });
        if (data.user?.locale) setLocale(data.user.locale, { notify: false });
        token = "";
        await options.onSignedIn(data.user);
        ui.toast(t("Password updated. You are signed in."), "success");
      } catch (error) {
        fieldError("reset-error", error.message);
        ui.loadingButton(button, false);
      }
    });
    root.querySelector("#reset-password").focus();
  }

  if (mode === "verify") {
    try {
      const data = await api.verifyEmail(token);
      token = "";
      const message = root.querySelector("#verify-message");
      if (message) message.textContent = t("Your email is verified. Thank you!");
      if (data.user?.email) {
        const note = document.createElement("p");
        note.className = "small muted";
        note.textContent = data.user.email;
        message?.after(note);
      }
      const foot = root.querySelector(".auth-foot");
      if (foot) {
        foot.innerHTML = options.onVerified
          ? `<button class="btn primary small" id="verify-continue" type="button">${ui.escapeHtml(t("Continue"))}</button>`
          : "";
        root.querySelector("#verify-continue")?.addEventListener("click", () => options.onVerified());
      }
    } catch (error) {
      fieldError("verify-error", error.message);
    }
  }

  if (config?.google_client_id && (mode === "login" || mode === "register")) {
    const ok = await loadGoogle(config.google_client_id, async (credential) => {
      try {
        const data = await api.googleSignIn(credential);
        if (data.user?.locale) setLocale(data.user.locale, { notify: false });
        await options.onSignedIn(data.user);
      } catch (error) {
        fieldError("auth-error", error.message);
      }
    });
    const slot = root.querySelector("#google-slot");
    if (ok && slot && window.google?.accounts?.id) {
      window.google.accounts.id.renderButton(slot, {
        theme: "outline",
        size: "large",
        text: "continue_with",
        shape: "pill",
        width: Math.min(340, slot.clientWidth || 320),
        locale: getLocale() === "ar" ? "ar" : "en",
        ux_mode: "popup",
      });
    } else if (slot) {
      slot.textContent = t("Google sign-in is unavailable right now.");
    }
  }
}
