const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export function getToken() {
  return localStorage.getItem("agw_token");
}

export function setToken(token) {
  if (token) localStorage.setItem("agw_token", token);
  else localStorage.removeItem("agw_token");
}

export async function apiRequest(path, options = {}) {
  const token = getToken();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (token) {
    headers["Authorization"] = `Token ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const message = data.detail || data.non_field_errors?.[0] || `Request failed (${res.status})`;
    throw new Error(message);
  }
  return data;
}
