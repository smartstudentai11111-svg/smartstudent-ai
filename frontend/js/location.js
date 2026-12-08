// Owner dashboard for the location study links.
//
// Everything here requires the ordinary session cookie: /api/auth/me decides
// whether the page is usable, and every /api/location/links request is filtered
// by the signed-in account on the server.

const linksBox = document.getElementById("links");
const detailBox = document.getElementById("detail");
const createdBox = document.getElementById("created");

let selected = new URLSearchParams(window.location.search).get("link") || "";
let timer = null;

function esc(value) {
  return String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[ch]);
}

function pct(value) {
  return value == null ? "—" : (value * 100).toFixed(1) + "%";
}

function timeAgo(iso) {
  const then = Date.parse(iso);
  if (!then) return "";
  const seconds = Math.max(0, Math.round((Date.now() - then) / 1000));
  if (seconds < 60) return "قبل " + seconds + " ثانية";
  if (seconds < 3600) return "قبل " + Math.round(seconds / 60) + " دقيقة";
  if (seconds < 86400) return "قبل " + Math.round(seconds / 3600) + " ساعة";
  return "قبل " + Math.round(seconds / 86400) + " يوم";
}

async function api(url, options) {
  const response = await fetch(url, Object.assign({ credentials: "same-origin" }, options || {}));
  let data = null;
  try {
    data = await response.json();
  } catch (err) {
    data = null;
  }
  return { ok: response.ok, status: response.status, data };
}

function renderLinks(links) {
  if (!links.length) {
    linksBox.innerHTML = '<p class="empty">ما فيه روابط بعد. أنشئ واحد من فوق.</p>';
    return;
  }
  let rows = "";
  for (const link of links) {
    rows +=
      '<tr class="' + (link.link_id === selected ? "selected" : "") + '" data-link="' + esc(link.link_id) + '">' +
        "<td>" + esc(link.link_id) + "</td>" +
        "<td>" + (esc(link.label) || '<span class="empty">—</span>') + "</td>" +
        '<td class="num">' + (link.views || 0) + "</td>" +
        '<td class="num">' + (link.consents || 0) + "</td>" +
        '<td class="num">' + (link.denied || 0) + "</td>" +
        '<td class="num">' + pct(link.consent_rate) + "</td>" +
        '<td><button class="ghost" type="button" data-copy="' + esc(link.share_url) + '">نسخ الرابط</button></td>' +
      "</tr>";
  }
  linksBox.innerHTML =
    "<table><thead><tr>" +
      "<th>#</th><th>الاسم</th><th>زيارات</th><th>موافقات</th><th>رفض</th><th>نسبة الموافقة</th><th></th>" +
    "</tr></thead><tbody>" + rows + "</tbody></table>" +
    '<small class="fine">اضغط على صف لعرض المواقع المسجلة له.</small>';

  linksBox.querySelectorAll("tr[data-link]").forEach((row) => {
    row.addEventListener("click", (event) => {
      if (event.target.closest("[data-copy]")) return;
      selected = row.getAttribute("data-link");
      loadDetail();
      loadLinks();
    });
  });
  linksBox.querySelectorAll("[data-copy]").forEach((button) => {
    button.addEventListener("click", () => {
      navigator.clipboard.writeText(button.getAttribute("data-copy")).then(() => {
        button.textContent = "تم النسخ ✓";
        setTimeout(() => { button.textContent = "نسخ الرابط"; }, 1400);
      });
    });
  });
}

async function loadLinks() {
  const result = await api("/api/location/links");
  if (result.status === 401) {
    linksBox.innerHTML = '<p class="empty">تحتاج تسجيل دخول. <a href="/">سجّل الدخول</a></p>';
    return;
  }
  if (!result.ok || !result.data) {
    linksBox.innerHTML = '<div class="card warn">تعذّر تحميل الروابط.</div>';
    return;
  }
  renderLinks(result.data.links || []);
}

function renderDetail(report) {
  const metrics = report.metrics || {};
  const link = report.link || {};
  const pings = report.pings || [];
  let rows = "";
  for (const ping of pings) {
    const maps = "https://www.google.com/maps?q=" + ping.lat + "," + ping.lon;
    rows +=
      "<li>" +
        '<a class="ltr" href="' + maps + '" target="_blank" rel="noopener">' +
          Number(ping.lat).toFixed(5) + ", " + Number(ping.lon).toFixed(5) +
        "</a>" +
        " — دقة " + Math.round(ping.acc || 0) + " م — " + timeAgo(ping.created_at) +
        (ping.ms == null ? "" : " — استغرق " + (ping.ms / 1000).toFixed(1) + " ث") +
      "</li>";
  }
  if (!rows) rows = "<li>ما فيه مواقع مسجلة لهذا الرابط.</li>";

  detailBox.hidden = false;
  detailBox.innerHTML =
    "<h2>الرابط " + esc(link.link_id) + (link.label ? " — " + esc(link.label) : "") + "</h2>" +
    '<span class="mono">' + esc(report.share_url || "") + "</span>" +
    '<div class="row" style="margin-bottom:14px">' +
      '<div style="flex:0 0 auto"><button class="ghost" type="button" id="copy-share">نسخ رابط المشاركة</button></div>' +
      '<div style="flex:0 0 auto"><a href="' + esc(report.share_url || "#") + '" target="_blank" rel="noopener"><button class="ghost" type="button">فتح كزائر</button></a></div>' +
      '<div style="flex:0 0 auto"><button class="danger" type="button" id="delete-link">حذف الرابط وبياناته</button></div>' +
    "</div>" +
    '<div class="row" style="margin-bottom:14px">' +
      '<div class="card flat" style="margin:0;text-align:center"><b>' + (metrics.views || 0) + "</b><br><small>زيارات</small></div>" +
      '<div class="card flat" style="margin:0;text-align:center"><b>' + (metrics.consents || 0) + "</b><br><small>موافقات</small></div>" +
      '<div class="card flat" style="margin:0;text-align:center"><b>' + (metrics.denied || 0) + "</b><br><small>رفض</small></div>" +
      '<div class="card flat" style="margin:0;text-align:center"><b>' + pct(metrics.consent_rate) + "</b><br><small>نسبة الموافقة</small></div>" +
      '<div class="card flat" style="margin:0;text-align:center"><b>' +
        (metrics.median_ms == null ? "—" : (metrics.median_ms / 1000).toFixed(1) + " ث") +
      "</b><br><small>وسيط الزمن</small></div>" +
    "</div>" +
    '<h2>أحدث المواقع</h2><ul class="pings">' + rows + "</ul>";

  document.getElementById("copy-share").addEventListener("click", () => {
    navigator.clipboard.writeText(report.share_url || "");
  });
  document.getElementById("delete-link").addEventListener("click", async () => {
    if (!confirm("حذف الرابط وكل بياناته؟")) return;
    const result = await api("/api/location/links/" + encodeURIComponent(link.link_id), { method: "DELETE" });
    if (result.ok) {
      selected = "";
      detailBox.hidden = true;
      loadLinks();
    }
  });
}

async function loadDetail() {
  if (!selected) return;
  const result = await api("/api/location/links/" + encodeURIComponent(selected));
  if (!result.ok || !result.data) {
    detailBox.hidden = true;
    return;
  }
  renderDetail(result.data);
}

document.getElementById("create").addEventListener("click", async (event) => {
  const button = event.currentTarget;
  button.disabled = true;
  const result = await api("/api/location/links", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      label: document.getElementById("label").value,
      variant: document.getElementById("variant").value,
    }),
  });
  button.disabled = false;
  if (!result.ok || !result.data) {
    createdBox.innerHTML = '<div class="card warn" style="margin-top:12px">تعذّر إنشاء الرابط.</div>';
    return;
  }
  createdBox.innerHTML =
    '<div style="margin-top:12px">' +
      '<label>رابط المشاركة (هذا اللي توزعه)</label>' +
      '<span class="mono">' + esc(result.data.share_url) + "</span>" +
    "</div>";
  selected = result.data.link.link_id;
  loadLinks();
  loadDetail();
});

// Owner (primary account) only, matching the sidebar entry that links here.
async function guard() {
  const result = await api("/api/auth/me");
  const role = result.data?.user?.role;
  if (!result.ok) {
    linksBox.innerHTML = '<p class="empty">تحتاج تسجيل دخول. <a href="/">سجّل الدخول</a></p>';
    return false;
  }
  if (role !== "owner") {
    document.querySelector(".wrap").innerHTML =
      '<div class="card warn" style="margin-top:40px">هذه الصفحة للحساب الأساسي فقط. <a href="/">رجوع للموقع</a></div>';
    return false;
  }
  return true;
}

guard().then((allowed) => {
  if (!allowed) return;
  loadLinks();
  if (selected) loadDetail();
  timer = setInterval(() => {
    loadLinks();
    if (selected) loadDetail();
  }, 15000);
});
window.addEventListener("beforeunload", () => clearInterval(timer));
