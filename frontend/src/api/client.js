import axios from "axios";

const MUTATING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export function getCookie(name) {
  const prefix = `${name}=`;
  const parts = document.cookie ? document.cookie.split(";") : [];
  for (const rawPart of parts) {
    const part = rawPart.trim();
    if (part.startsWith(prefix)) {
      return decodeURIComponent(part.slice(prefix.length));
    }
  }
  return null;
}

const apiClient = axios.create({
  baseURL: "/api",
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const method = (config.method || "GET").toUpperCase();
  if (MUTATING_METHODS.has(method)) {
    const csrfToken = getCookie("csrf_access_token");
    if (csrfToken) {
      config.headers["X-CSRF-TOKEN"] = csrfToken;
    }
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status;
    const url = error.config?.url || "";
    const skipAuthExpired = Boolean(error.config?._skipAuthExpiredEvent);
    const isAuthEntrypoint = url.includes("/auth/login") || url.includes("/auth/register");

    if (status === 401 && !skipAuthExpired && !isAuthEntrypoint) {
      window.dispatchEvent(
        new CustomEvent("auth:expired", {
          detail: {
            message:
              error.response?.data?.error?.message ||
              "Your session has expired. Please log in again.",
          },
        })
      );
    }
    return Promise.reject(error);
  }
);

export function extractApiError(error, fallbackMessage = "Something went wrong.") {
  return error?.response?.data?.error?.message || fallbackMessage;
}

export default apiClient;
