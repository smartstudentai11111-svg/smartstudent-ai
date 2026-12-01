// Thin fetch wrapper. Every failure becomes an Error with the server's detail
// message so the views can show it verbatim instead of a generic failure.

const BASE = "/api";

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(BASE + path, options);
  } catch (error) {
    throw new Error("Cannot reach the server. Is the FastAPI process running?");
  }

  if (response.status === 204) return null;

  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json")
    ? await response.json().catch(() => null)
    : await response.text();

  if (response.status === 401 && !path.startsWith("/auth/")) {
    window.dispatchEvent(new CustomEvent("app:unauthorized"));
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    if (payload && typeof payload === "object" && payload.detail) {
      message = typeof payload.detail === "string"
        ? payload.detail
        : JSON.stringify(payload.detail);
    } else if (typeof payload === "string" && payload.trim()) {
      message = payload;
    }
    throw new Error(message);
  }
  return payload;
}

function jsonRequest(method, path, body) {
  return request(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export const api = {
  login: (body) => jsonRequest("POST", "/auth/login", body),
  register: (body) => jsonRequest("POST", "/auth/register", body),
  logout: () => jsonRequest("POST", "/auth/logout", {}),
  me: () => request("/auth/me"),
  updateAccount: (body) => jsonRequest("PATCH", "/auth/me", body),
  demoAccount: () => request("/auth/demo"),
  authConfig: () => request("/auth/config"),
  forgotPassword: (body) => jsonRequest("POST", "/auth/forgot-password", body),
  resetPassword: (body) => jsonRequest("POST", "/auth/reset-password", body),
  verifyEmail: (token) => jsonRequest("POST", "/auth/verify-email", { token }),
  resendVerification: () => jsonRequest("POST", "/auth/verify-email/request", {}),
  googleSignIn: (credential) => jsonRequest("POST", "/auth/google", { credential }),
  changePassword: (body) => jsonRequest("POST", "/auth/change-password", body),
  uploadAvatar: (formData) => request("/auth/me/avatar", { method: "POST", body: formData }),
  deleteAvatar: () => request("/auth/me/avatar", { method: "DELETE" }),
  avatarUrl: (userId) => `${BASE}/auth/avatar/${encodeURIComponent(userId)}`,
  adminMe: () => request("/admin/me"),
  adminOverview: () => request("/admin/overview"),
  adminUsers: (q = "") => request(`/admin/users?${new URLSearchParams(q ? { q } : {}).toString()}`),
  adminSetRole: (userId, role) => jsonRequest("POST", `/admin/users/${userId}/role`, { role }),
  adminAudit: () => request("/admin/audit"),

  communityPosts: (course = "", q = "") => {
    const params = new URLSearchParams();
    if (course) params.set("course", course);
    if (q) params.set("q", q);
    return request(`/community/posts?${params.toString()}`);
  },
  communityPost: (id) => request(`/community/posts/${encodeURIComponent(id)}`),
  communityCreatePost: (formData) => request("/community/posts", { method: "POST", body: formData }),
  communityAddComment: (postId, formData) => request(`/community/posts/${encodeURIComponent(postId)}/comments`, { method: "POST", body: formData }),
  communityDeletePost: (postId) => request(`/community/posts/${encodeURIComponent(postId)}`, { method: "DELETE" }),
  communityDeleteComment: (commentId) => request(`/community/comments/${encodeURIComponent(commentId)}`, { method: "DELETE" }),
  communityAttachmentUrl: (postId) => `${BASE}/community/posts/${encodeURIComponent(postId)}/attachment`,
  communityCommentAttachmentUrl: (commentId) => `${BASE}/community/comments/${encodeURIComponent(commentId)}/attachment`,
  adminListAdmins: () => request("/admin/admins"),
  adminCreateAdmin: (body) => jsonRequest("POST", "/admin/admins", body),
  adminSetPermissions: (userId, permissions) =>
    jsonRequest("PATCH", `/admin/admins/${userId}/permissions`, { permissions }),

  meta: () => request("/meta"),
  dashboard: () => request("/dashboard"),
  systemInfo: () => request("/system/info"),

  listDocuments: ({ search = "", category = "", course = "", limit = 300 } = {}) => {
    const params = new URLSearchParams();
    if (search) params.set("search", search);
    if (category) params.set("category", category);
    if (course) params.set("course", course);
    params.set("limit", String(limit));
    return request(`/documents?${params.toString()}`);
  },
  getDocument: (docId) => request(`/documents/${encodeURIComponent(docId)}`),
  createDocument: (body) => jsonRequest("POST", "/documents", body),
  updateDocument: (docId, body) => jsonRequest("PATCH", `/documents/${encodeURIComponent(docId)}`, body),
  deleteDocument: (docId) => request(`/documents/${encodeURIComponent(docId)}`, { method: "DELETE" }),
  uploadDocument: (formData) => request("/documents/upload", { method: "POST", body: formData }),

  listTasks: ({ completed = null, course = "" } = {}) => {
    const params = new URLSearchParams();
    if (completed !== null) params.set("completed", String(completed));
    if (course) params.set("course", course);
    return request(`/tasks?${params.toString()}`);
  },
  getTask: (taskId) => request(`/tasks/${encodeURIComponent(taskId)}`),
  createTask: (body) => jsonRequest("POST", "/tasks", body),
  updateTask: (taskId, body) => jsonRequest("PATCH", `/tasks/${encodeURIComponent(taskId)}`, body),
  deleteTask: (taskId) => request(`/tasks/${encodeURIComponent(taskId)}`, { method: "DELETE" }),

  search: (body) => jsonRequest("POST", "/search", body),
  compare: (body) => jsonRequest("POST", "/search/compare", body),
  assistant: (body) => jsonRequest("POST", "/assistant", body),
  chat: (body) => jsonRequest("POST", "/chat", body),

  evaluationQueries: () => request("/evaluation/queries"),
  evaluationLatest: () => request("/evaluation/latest"),
  runEvaluation: (body) => jsonRequest("POST", "/evaluation/run", body),
  reportUrl: (format) => `${BASE}/evaluation/download?format=${format}`,
};
