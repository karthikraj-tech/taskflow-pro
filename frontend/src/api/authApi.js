import apiClient from "./client";

export async function registerUser(payload) {
  const response = await apiClient.post("/auth/register", payload);
  return response.data.user;
}

export async function loginUser(payload) {
  const response = await apiClient.post("/auth/login", payload);
  return response.data.user;
}

export async function logoutUser() {
  const response = await apiClient.post("/auth/logout");
  return response.data;
}

export async function fetchCurrentUser({ silent = false } = {}) {
  const response = await apiClient.get("/auth/me", {
    _skipAuthExpiredEvent: silent,
  });
  return response.data.user;
}
