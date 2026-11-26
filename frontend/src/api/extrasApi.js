import apiClient from "./client";

export async function fetchComments(boardId, taskId) {
  const res = await apiClient.get(`/boards/${boardId}/tasks/${taskId}/comments`);
  return res.data.comments;
}

export async function createComment(boardId, taskId, body) {
  const res = await apiClient.post(`/boards/${boardId}/tasks/${taskId}/comments`, { body });
  return res.data.comment;
}

export async function deleteComment(boardId, taskId, commentId) {
  const res = await apiClient.delete(
    `/boards/${boardId}/tasks/${taskId}/comments/${commentId}`
  );
  return res.data;
}

export async function fetchTaskActivity(boardId, taskId, { page = 1, per_page = 30 } = {}) {
  const res = await apiClient.get(`/boards/${boardId}/tasks/${taskId}/activity`, {
    params: { page, per_page },
  });
  return res.data; // { items, pagination }
}

export async function fetchBoardAnalytics(boardId) {
  const res = await apiClient.get(`/boards/${boardId}/analytics`);
  return res.data;
}
