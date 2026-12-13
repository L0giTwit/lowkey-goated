/* Typed-style REST API client for SaathRide FastAPI backend */

import { mockRequest } from "./mockAdapter.js";
import { state } from "../store/state.js";

function randomKey() {
  return `idem-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

export class ApiError extends Error {
  constructor(message, status = 500, code = "API_ERROR") {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export async function request(path, options = {}) {
  if (state.useOfflineMock) {
    return mockRequest(path, options, state.user);
  }

  const base = state.apiBase.replace(/\/+$/, "");
  const headers = { ...(options.headers || {}) };
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (options.idempotent && !headers["Idempotency-Key"]) {
    headers["Idempotency-Key"] = randomKey();
  }
  if (state.token) {
    headers["Authorization"] = `Bearer ${state.token}`;
  }

  let resp;
  try {
    resp = await fetch(`${base}${path}`, { ...options, headers });
  } catch {
    throw new ApiError("Cannot reach SaathRide backend. Check your connection or backend status.", 0, "NETWORK_ERROR");
  }

  const text = await resp.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { message: text };
  }

  if (!resp.ok) {
    if (resp.status === 401 && state.token) {
      // Handle expired token cleanly
      state.clearSession();
    }
    const msg =
      data?.message ||
      (Array.isArray(data?.detail) ? data.detail[0]?.msg : data?.detail) ||
      `Request failed (${resp.status})`;
    throw new ApiError(msg, resp.status, data?.error_code || "HTTP_ERROR");
  }
  return data;
}

export const api = {
  health: () => request("/health"),

  auth: {
    login: (payload) => request("/api/v1/auth/login", { method: "POST", body: JSON.stringify(payload) }),
    register: (payload) => request("/api/v1/auth/register", { method: "POST", body: JSON.stringify(payload) }),
    me: () => request("/api/v1/users/me"),
    updateMe: (payload) => request("/api/v1/users/me", { method: "PATCH", body: JSON.stringify(payload) })
  },

  posts: {
    list: (page = 1, limit = 50) => request(`/api/v1/travel-posts?page=${page}&limit=${limit}`),
    get: (id) => request(`/api/v1/travel-posts/${encodeURIComponent(id)}`),
    create: (payload) =>
      request("/api/v1/travel-posts", { method: "POST", body: JSON.stringify(payload), idempotent: true }),
    update: (id, payload) =>
      request(`/api/v1/travel-posts/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(payload) }),
    cancel: (id) => request(`/api/v1/travel-posts/${encodeURIComponent(id)}`, { method: "DELETE" })
  },

  board: {
    get: (params = {}) => {
      const qs = new URLSearchParams();
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
      });
      return request(`/api/v1/term-break-board?${qs.toString()}`);
    }
  },

  matches: {
    search: (payload) => request("/api/v1/matches/search", { method: "POST", body: JSON.stringify(payload) }),
    forPost: (postId) => request(`/api/v1/travel-posts/${encodeURIComponent(postId)}/matches`)
  },

  groups: {
    listMy: () => request("/api/v1/groups/my"),
    get: (id) => request(`/api/v1/groups/${encodeURIComponent(id)}`),
    create: (payload) =>
      request("/api/v1/groups", { method: "POST", body: JSON.stringify(payload), idempotent: true }),
    members: (id) => request(`/api/v1/groups/${encodeURIComponent(id)}/members`),
    join: (id, payload) =>
      request(`/api/v1/groups/${encodeURIComponent(id)}/join`, {
        method: "POST",
        body: JSON.stringify(payload),
        idempotent: true
      }),
    leave: (id) => request(`/api/v1/groups/${encodeURIComponent(id)}/leave`, { method: "POST" }),
    cancel: (id) => request(`/api/v1/groups/${encodeURIComponent(id)}/cancel`, { method: "POST" }),
    myRequests: () => request("/api/v1/join-requests/my"),
    groupRequests: (id) => request(`/api/v1/groups/${encodeURIComponent(id)}/requests`),
    acceptRequest: (reqId) => request(`/api/v1/join-requests/${encodeURIComponent(reqId)}/accept`, { method: "POST" }),
    rejectRequest: (reqId) => request(`/api/v1/join-requests/${encodeURIComponent(reqId)}/reject`, { method: "POST" })
  },

  pickups: {
    approved: () => request("/api/v1/pickup-points"),
    proposals: (groupId) => request(`/api/v1/groups/${encodeURIComponent(groupId)}/pickup-proposals`),
    propose: (groupId, payload) =>
      request(`/api/v1/groups/${encodeURIComponent(groupId)}/pickup-proposals`, {
        method: "POST",
        body: JSON.stringify(payload),
        idempotent: true
      }),
    vote: (groupId, propId, vote) =>
      request(`/api/v1/groups/${encodeURIComponent(groupId)}/pickup-proposals/${encodeURIComponent(propId)}/vote`, {
        method: "POST",
        body: JSON.stringify({ vote })
      }),
    confirm: (groupId, proposalId) =>
      request(`/api/v1/groups/${encodeURIComponent(groupId)}/confirm-pickup`, {
        method: "POST",
        body: JSON.stringify({ proposal_id: proposalId || null })
      })
  },

  trips: {
    listMy: () => request("/api/v1/trips/my"),
    get: (id) => request(`/api/v1/trips/${encodeURIComponent(id)}`),
    confirmDeparture: (id) => request(`/api/v1/trips/${encodeURIComponent(id)}/confirm-departure`, { method: "POST" }),
    complete: (id) => request(`/api/v1/trips/${encodeURIComponent(id)}/complete`, { method: "POST" }),
    cancel: (id) => request(`/api/v1/trips/${encodeURIComponent(id)}/cancel`, { method: "POST" })
  },

  reports: {
    submit: (payload) =>
      request("/api/v1/reports", { method: "POST", body: JSON.stringify(payload), idempotent: true }),
    listMy: () => request("/api/v1/reports/my")
  },

  admin: {
    dashboard: () => request("/api/v1/admin/dashboard"),
    users: () => request("/api/v1/admin/users"),
    verifyUser: (id, reason) =>
      request(`/api/v1/admin/users/${encodeURIComponent(id)}/verify`, {
        method: "POST",
        body: JSON.stringify({ reason })
      }),
    suspendUser: (id, reason) =>
      request(`/api/v1/admin/users/${encodeURIComponent(id)}/suspend`, {
        method: "POST",
        body: JSON.stringify({ reason })
      }),
    reports: () => request("/api/v1/admin/reports"),
    updateReport: (id, payload) =>
      request(`/api/v1/admin/reports/${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: JSON.stringify(payload)
      }),
    createPickup: (payload) =>
      request("/api/v1/admin/pickup-points", { method: "POST", body: JSON.stringify(payload) }),
    updatePickup: (id, payload) =>
      request(`/api/v1/admin/pickup-points/${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: JSON.stringify(payload)
      })
  }
};
