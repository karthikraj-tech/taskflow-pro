import apiClient from "./client";

export async function fetchBoardTasks(boardId, params = {}) {
  const res = await apiClient.get(`/boards/${boardId}/tasks`, {
    params: { per_page: 100, sort_by: "position", sort_dir: "asc", ...params },
  });
  return res.data; // { items, pagination }
}

export async function createTask(boardId, payload) {
  const res = await apiClient.post(`/boards/${boardId}/tasks`, payload);
  return res.data.task;
}

export async function updateTask(boardId, taskId, payload) {
  const res = await apiClient.patch(`/boards/${boardId}/tasks/${taskId}`, payload);
  return res.data.task;
}

export async function moveTask(boardId, taskId, { status, position, version }) {
  const res = await apiClient.patch(`/boards/${boardId}/tasks/${taskId}/move`, {
    status,
    position,
    version,
  });
  return res.data; // { task, affected_positions }
}

export async function deleteTask(boardId, taskId) {
  const res = await apiClient.delete(`/boards/${boardId}/tasks/${taskId}`);
  return res.data;
}
