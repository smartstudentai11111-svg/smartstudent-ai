// Admin site: sign in, then users, content, search logs, admins and the audit trail.

const API = "/api";
const state = { me: null, tab: "overview" };

const el = (id) => document.getElementById(id);
const esc = (value) =>
  String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");

function toast(message, type = "") {
  const node = document.createElement("div");
  node.className = `toast ${type}`;
  node.textContent = message;
  el("toasts").appendChild(node);
  setTimeout(() => node.remove(), 4500);
}

async function req(path, options = {}) {
  const response = await fetch(API + path, {
    ...options,
    headers: options.body ? { "Content-Type": "application/json", ...(options.headers || {}) } : options.headers,
  });
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(typeof detail === "string" ? detail : `فشل الطلب (${response.status})`);
  }
  return data;
}

const fmt = (value) => (value ? new Date(value).toLocaleString("ar", { dateStyle: "short", timeStyle: "short" }) : "-");
const initials = (user) => (user?.name || user?.email || "?").trim().slice(0, 1).toUpperCase();
const avatar = (user) =>
  user?.avatar_path
    ? `<img class="avatar" src="/api/auth/avatar/${encodeURIComponent(user.user_id)}" alt="" />`
    : `<div class="avatar">${esc(initials(user))}</div>`;

function can(permission) {
  return state.me?.role === "owner" || Boolean(state.me?.permissions?.[permission]);
}

// -- sign in -------------------------------------------------------------
async function boot() {
  try {
    const data = await req("/admin/me");
    state.me = data;
    showShell();
  } catch {
    showLogin();
  }
}

function showLogin() {
  el("login").hidden = false;
  el("shell").hidden = true;
  el("login-email").focus();
}

function showShell() {
  el("login").hidden = true;
  el("shell").hidden = false;
  const admin = state.me.admin;
  el("whoami").textContent = `${admin.name} · ${admin.email} · ${state.me.role === "owner" ? "صاحب الحساب" : "مشرف"}`;
  renderTabs();
  openTab("overview");
}

el("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = el("login-submit");
  el("login-error").hidden = true;
  button.disabled = true;
  button.textContent = "جارٍ الدخول...";
  try {
    await req("/admin/login", {
      method: "POST",
      body: JSON.stringify({ email: el("login-email").value.trim(), password: el("login-password").value }),
    });
    const data = await req("/admin/me");
    state.me = data;
    showShell();
  } catch (error) {
    const message = /not an admin|Admin access|403/i.test(error.message)
      ? "هذا الحساب ليس حساب إدارة."
      : /incorrect/i.test(error.message)
        ? "البريد أو كلمة المرور غير صحيحة."
        : /suspended/i.test(error.message)
          ? "هذا الحساب محظور."
          : error.message;
    el("login-error").textContent = message;
    el("login-error").hidden = false;
  } finally {
    button.disabled = false;
    button.textContent = "دخول";
  }
});

el("logout").addEventListener("click", async () => {
  await req("/admin/logout", { method: "POST", body: "{}" }).catch(() => {});
  window.location.reload();
});

// -- tabs ----------------------------------------------------------------
const TABS = {
  overview: "نظرة عامة",
  users: "المستخدمون",
  community: "المجتمع",
  admins: "المشرفون",
  audit: "سجل العمليات",
};

function renderTabs() {
  document.querySelectorAll(".tab").forEach((button) => {
    const tab = button.dataset.tab;
    const allowed = tab === "admins" || tab === "audit" ? can("admins") : true;
    button.hidden = !allowed;
  });
}

function openTab(tab) {
  state.tab = tab;
  document.querySelectorAll(".tab").forEach((button) => button.classList.toggle("active", button.dataset.tab === tab));
  el("content").innerHTML = `<div class="skeleton"></div>`;
  RENDER[tab]?.().catch((error) => {
    el("content").innerHTML = `<div class="notice err">${esc(error.message)}</div>`;
  });
}

document.querySelectorAll(".tab").forEach((button) => {
  button.addEventListener("click", () => openTab(button.dataset.tab));
});

// -- overview ------------------------------------------------------------
async function renderOverview() {
  const data = await req("/admin/overview");
  const s = data.stats;
  const recentUsers = data.recent_users?.length
    ? `<table>
        <thead><tr><th>الاسم</th><th>البريد</th><th>الدور</th><th>الحالة</th><th>انضم</th></tr></thead>
        <tbody>${data.recent_users
          .map(
            (user) => `<tr>
              <td>${esc(user.name)}<div class="muted">@${esc(user.username || "-")}</div></td>
              <td>${esc(user.email)}</td>
              <td><span class="badge ${user.role === "owner" ? "blue" : user.role === "admin" ? "amber" : ""}">${esc(
                user.role === "owner" ? "صاحب الحساب" : user.role === "admin" ? "مشرف" : "طالب"
              )}</span></td>
              <td>${user.email_verified ? `<span class="badge green">مؤكد</span>` : `<span class="badge">غير مؤكد</span>`}</td>
              <td class="muted">${fmt(user.created_at)}</td>
            </tr>`
          )
          .join("")}</tbody>
      </table>`
    : `<div class="empty">لا توجد حسابات بعد.</div>`;
  el("content").innerHTML = `
    <div>
      <h1>نظرة عامة</h1>
      <p class="sub">كل شي على مستوى الموقع: الأرقام، آخر الحسابات وآخر العمليات الإدارية. محتوى الطلاب وسجل بحثهم غير متاح للإدارة حفاظًا على الخصوصية.</p>
    </div>
    <div class="cards">
      ${stat("الحسابات", s.users)}
      ${stat("الطلاب", s.students)}
      ${stat("المشرفون", s.admins)}
      ${stat("المستندات", s.documents)}
      ${stat("المهام", s.tasks)}
      ${stat("عمليات البحث", s.searches_total)}
      ${stat("بحث اليوم", s.searches_today)}
      ${stat("تسجيلات اليوم", s.new_users_today)}
      ${stat("جلسات مفتوحة", s.sessions)}
      ${stat("محظورون", s.banned)}
    </div>
    <div class="card">
      <h2>البريد الإلكتروني</h2>
      <p class="sub">${
        data.mail.provider === "outbox"
          ? "غير مُعد: رسائل التحقق تظهر كرابط داخل الموقع فقط. أضف مزوّد بريد في .env ليصل البريد للشخص نفسه."
          : `يُرسل عبر ${esc(data.mail.provider)} من ${esc(data.mail.from)}`
      }</p>
    </div>
    <div class="card">
      <h2>آخر الحسابات</h2>
      ${recentUsers}
    </div>
    <div class="card">
      <h2>آخر العمليات الإدارية</h2>
      ${auditTable(data.recent_actions)}
    </div>`;
}

function stat(label, value) {
  return `<div class="stat"><div class="k">${esc(label)}</div><div class="v">${Number(value ?? 0).toLocaleString("ar")}</div></div>`;
}

// -- users ---------------------------------------------------------------
async function renderUsers(query = "") {
  const data = await req(`/admin/users?${query ? `q=${encodeURIComponent(query)}` : ""}`);
  el("content").innerHTML = `
    <div>
      <h1>المستخدمون</h1>
      <p class="sub">${data.users.length} حساب. تُدار الأدوار والصلاحيات من هنا؛ لا حظر ولا حذف.</p>
    </div>
    <div class="card">
      <div class="toolbar" style="margin-bottom:12px">
        <input class="input" id="user-search" placeholder="ابحث بالاسم أو البريد أو المعرّف" value="${esc(query)}" />
        <button class="btn small" id="user-search-btn" type="button">بحث</button>
      </div>
      <table>
        <thead><tr>
          <th></th><th>الاسم</th><th>البريد</th><th>الدور</th><th>الحالة</th>
          <th>مستندات</th><th></th>
        </tr></thead>
        <tbody>
          ${data.users
            .map(
              (user) => `<tr>
                <td>${avatar(user)}</td>
                <td>
                  <div><strong>${esc(user.name)}</strong></div>
                  <div class="muted">@${esc(user.username || "-")}</div>
                </td>
                <td>${esc(user.email)}</td>
                <td><span class="badge ${user.role === "owner" ? "blue" : user.role === "admin" ? "amber" : ""}">${esc(
                  user.role === "owner" ? "صاحب الحساب" : user.role === "admin" ? "مشرف" : "طالب"
                )}</span></td>
                <td>${
                  user.is_banned
                    ? `<span class="badge red">محظور</span>`
                    : user.email_verified
                      ? `<span class="badge green">مؤكد</span>`
                      : `<span class="badge">غير مؤكد</span>`
                }</td>
                <td>${user.documents}</td>
                <td>
                  <div class="toolbar">
                    <button class="btn small ghost" data-username="${esc(user.user_id)}" data-current="${esc(user.username || "")}">تعديل اليوزر</button>
                    ${user.role === "student" && state.me.role === "owner" ? `<button class="btn small" data-promote="${esc(user.user_id)}">ترقية لمشرف</button>` : ""}
                  </div>
                </td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>`;

  el("user-search-btn").addEventListener("click", () => renderUsers(el("user-search").value.trim()));
  el("user-search").addEventListener("keydown", (event) => {
    if (event.key === "Enter") renderUsers(el("user-search").value.trim());
  });

  el("content").querySelectorAll("[data-username]").forEach((button) => {
    button.addEventListener("click", async () => {
      const answer = window.prompt(
        "اسم المستخدم الجديد (3-24 حرفًا إنجليزيًا أو أرقام أو . أو _). اتركه فارغًا لإزالته:",
        button.dataset.current || ""
      );
      if (answer === null) return;
      try {
        await req(`/admin/users/${button.dataset.username}/username`, {
          method: "PATCH",
          body: JSON.stringify({ username: answer.trim() }),
        });
        toast("تم تحديث اسم المستخدم", "ok");
        renderUsers(query);
      } catch (error) {
        toast(error.message, "err");
      }
    });
  });
  el("content").querySelectorAll("[data-promote]").forEach((button) => {
    button.addEventListener("click", async () => {
      if (!window.confirm("ترقية الحساب إلى مشرف؟")) return;
      await req(`/admin/users/${button.dataset.promote}/role`, { method: "POST", body: JSON.stringify({ role: "admin" }) });
      toast("تمت الترقية. حدّد صلاحياته من تبويب المشرفين.", "ok");
      renderUsers(query);
    });
  });
}

// -- admins --------------------------------------------------------------
const PERMISSION_LABELS = {
  users: "إدارة المستخدمين والأدوار",
  admins: "إدارة المشرفين",
};

async function renderAdmins() {
  const data = await req("/admin/admins");
  el("content").innerHTML = `
    <div>
      <h1>المشرفون</h1>
      <p class="sub">لا يمكن لأي شخص أن يصبح مشرفًا من الموقع. الحساب يُنشأ هنا فقط بالبريد وكلمة المرور.</p>
    </div>
    <div class="card">
      <h2>إضافة مشرف</h2>
      <form id="admin-form">
        <div class="toolbar" style="margin-bottom:10px">
          <input class="input" id="admin-name" placeholder="الاسم" required />
          <input class="input" id="admin-email" type="email" placeholder="البريد الإلكتروني" required />
          <input class="input" id="admin-password" type="password" placeholder="كلمة مرور (8 أحرف على الأقل)" minlength="8" required />
        </div>
        <div class="permissions" style="margin-bottom:12px">
          ${Object.entries(PERMISSION_LABELS)
            .map(
              ([key, label]) =>
                `<label><input type="checkbox" data-perm="${key}" ${
                  key === "users" ? "checked" : ""
                } /> ${esc(label)}</label>`
            )
            .join("")}
        </div>
        <button class="btn primary" type="submit">إنشاء الحساب</button>
      </form>
    </div>
    <div class="card">
      <h2>الحسابات الإدارية</h2>
      <table>
        <thead><tr><th>الاسم</th><th>البريد</th><th>الدور</th><th>الصلاحيات</th></tr></thead>
        <tbody>
          ${data.admins
            .map(
              (admin) => `<tr>
                <td>${esc(admin.name)}<div class="muted">@${esc(admin.username || "-")}</div></td>
                <td>${esc(admin.email)}</td>
                <td><span class="badge ${admin.role === "owner" ? "blue" : "amber"}">${esc(admin.role === "owner" ? "صاحب الحساب" : "مشرف")}</span></td>
                <td>
                  ${
                    admin.role === "owner"
                      ? `<span class="badge green">كل الصلاحيات</span>`
                      : `<div class="permissions">
                           ${Object.entries(PERMISSION_LABELS)
                             .map(
                               ([key, label]) =>
                                 `<label><input type="checkbox" data-perm-user="${esc(admin.user_id)}" data-perm-name="${key}" ${
                                   admin.permissions?.[key] ? "checked" : ""
                                 } /> ${esc(label)}</label>`
                             )
                             .join("")}
                         </div>`
                  }
                </td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>`;

  el("admin-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const permissions = {};
    el("content").querySelectorAll("[data-perm]").forEach((box) => {
      permissions[box.dataset.perm] = box.checked;
    });
    try {
      await req("/admin/admins", {
        method: "POST",
        body: JSON.stringify({
          name: el("admin-name").value.trim(),
          email: el("admin-email").value.trim(),
          password: el("admin-password").value,
          permissions,
        }),
      });
      toast("تم إنشاء المشرف", "ok");
      renderAdmins();
    } catch (error) {
      toast(error.message, "err");
    }
  });

  el("content").querySelectorAll("[data-perm-user]").forEach((box) => {
    box.addEventListener("change", async () => {
      const userId = box.dataset.permUser;
      const permissions = {};
      el("content")
        .querySelectorAll(`[data-perm-user="${userId}"]`)
        .forEach((input) => {
          permissions[input.dataset.permName] = input.checked;
        });
      try {
        await req(`/admin/admins/${userId}/permissions`, { method: "PATCH", body: JSON.stringify({ permissions }) });
        toast("تم تحديث الصلاحيات", "ok");
      } catch (error) {
        toast(error.message, "err");
        box.checked = !box.checked;
      }
    });
  });
}

// -- audit ---------------------------------------------------------------
const ACTION_LABELS = {
  create_admin: "إنشاء مشرف",
  set_permissions: "تعديل صلاحيات",
  set_role: "تغيير دور",
  set_username: "تغيير معرّف مستخدم",
};

function auditTable(actions) {
  if (!actions?.length) return `<div class="empty">لا توجد عمليات بعد.</div>`;
  return `<table>
      <thead><tr><th>العملية</th><th>المنفّذ</th><th>الهدف</th><th>التفاصيل</th><th>الوقت</th></tr></thead>
      <tbody>${actions
        .map(
          (action) => `<tr>
            <td>${esc(ACTION_LABELS[action.action] || action.action)}</td>
            <td>${esc(action.actor_email || action.actor_id || "-")}</td>
            <td class="muted">${esc(action.target || "-")}</td>
            <td class="wrap muted">${esc(action.detail || "-")}</td>
            <td class="muted">${fmt(action.created_at)}</td>
          </tr>`
        )
        .join("")}</tbody>
    </table>`;
}

async function renderAudit() {
  const data = await req("/admin/audit");
  el("content").innerHTML = `
    <div>
      <h1>سجل العمليات</h1>
      <p class="sub">كل إجراء إداري مسجّل مع من قام به ومتى.</p>
    </div>
    <div class="card">${auditTable(data.actions)}</div>`;
}

// -- community (admin review) -------------------------------------------
async function renderCommunity(query = "") {
  const data = await req(`/admin/community/posts?${query ? `q=${encodeURIComponent(query)}` : ""}`);
  el("content").innerHTML = `
    <div>
      <h1>المجتمع — مراجعة</h1>
      <p class="sub">${data.posts.length} منشور. يمكن للمشرفين مراجعة المنشورات والتعليقات وحذفها.</p>
    </div>
    <div class="card">
      <div class="toolbar" style="margin-bottom:12px">
        <input class="input" id="comm-search" placeholder="ابحث في المنشورات..." value="${esc(query)}" />
        <button class="btn small" id="comm-search-btn" type="button">بحث</button>
      </div>
      <table>
        <thead><tr><th>العنوان</th><th>الكاتب</th><th>المادة</th><th>تعليقات</th><th>التاريخ</th><th></th></tr></thead>
        <tbody>
          ${data.posts
            .map(
              (post) => `<tr>
                <td><strong>${esc(post.title)}</strong><div class="muted small">${esc((post.body || "").slice(0, 80))}</div></td>
                <td>${esc(post.author_name || post.user_id)}</td>
                <td>${esc(post.course || "-")}</td>
                <td>${post.comment_count || 0}</td>
                <td class="muted">${fmt(post.created_at)}</td>
                <td>
                  <div class="toolbar">
                    <button class="btn small ghost" data-view="${esc(post.post_id)}">عرض</button>
                    <button class="btn small danger" data-del="${esc(post.post_id)}">حذف</button>
                  </div>
                </td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>`;

  el("comm-search-btn").addEventListener("click", () => renderCommunity(el("comm-search").value.trim()));
  el("comm-search").addEventListener("keydown", (event) => {
    if (event.key === "Enter") renderCommunity(el("comm-search").value.trim());
  });

  el("content").querySelectorAll("[data-view]").forEach((button) => {
    button.addEventListener("click", async () => {
      const postId = button.dataset.view;
      try {
        const detail = await req(`/admin/community/posts/${postId}`);
        const post = detail.post;
        const comments = detail.comments || [];
        el("content").innerHTML = `
          <div class="toolbar" style="margin-bottom:12px">
            <button class="btn small ghost" id="back-comm">← رجوع</button>
            <button class="btn small danger" id="del-post" data-id="${esc(post.post_id)}">حذف المنشور</button>
          </div>
          <div class="card">
            <h2>${esc(post.title)}</h2>
            <div class="muted small">${esc(post.author_name || post.user_id)} · ${fmt(post.created_at)}${post.course ? ` · ${esc(post.course)}` : ""}</div>
            <p style="margin-top:10px;white-space:pre-wrap">${esc(post.body)}</p>
            ${post.attachment_name ? `<div class="muted small">📎 ${esc(post.attachment_name)}</div>` : ""}
          </div>
          <div class="card">
            <h2>التعليقات (${comments.length})</h2>
            ${comments.length
              ? comments
                  .map(
                    (c) => `<div style="padding:10px 0;border-bottom:1px solid var(--border)">
                      <div class="muted small">${esc(c.author_name || c.user_id)} · ${fmt(c.created_at)}</div>
                      <div style="margin-top:4px;white-space:pre-wrap">${esc(c.body)}</div>
                      ${c.attachment_name ? `<div class="muted small">📎 ${esc(c.attachment_name)}</div>` : ""}
                      <button class="btn small danger" style="margin-top:6px" data-delc="${esc(c.comment_id)}">حذف التعليق</button>
                    </div>`
                  )
                  .join("")
              : `<div class="empty">لا تعليقات.</div>`}
          </div>`;
        el("back-comm").addEventListener("click", () => renderCommunity(query));
        el("del-post").addEventListener("click", async () => {
          if (!window.confirm("حذف المنشور وجميع تعليقاته؟")) return;
          try {
            await req(`/admin/community/posts/${postId}`, { method: "DELETE" });
            toast("تم الحذف", "ok");
            renderCommunity(query);
          } catch (error) {
            toast(error.message, "err");
          }
        });
        el("content").querySelectorAll("[data-delc]").forEach((btn) => {
          btn.addEventListener("click", async () => {
            if (!window.confirm("حذف التعليق؟")) return;
            try {
              await req(`/admin/community/comments/${btn.dataset.delc}`, { method: "DELETE" });
              toast("تم الحذف", "ok");
              renderCommunity(query);
            } catch (error) {
              toast(error.message, "err");
            }
          });
        });
      } catch (error) {
        toast(error.message, "err");
      }
    });
  });

  el("content").querySelectorAll("[data-del]").forEach((button) => {
    button.addEventListener("click", async () => {
      if (!window.confirm("حذف المنشور وجميع تعليقاته؟")) return;
      try {
        await req(`/admin/community/posts/${button.dataset.del}`, { method: "DELETE" });
        toast("تم الحذف", "ok");
        renderCommunity(query);
      } catch (error) {
        toast(error.message, "err");
      }
    });
  });
}

const RENDER = {
  overview: renderOverview,
  users: () => renderUsers(""),
  community: renderCommunity,
  admins: renderAdmins,
  audit: renderAudit,
};

boot();
