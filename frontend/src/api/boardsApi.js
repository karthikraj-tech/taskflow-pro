import apiClient from "./client";

export async function fetchBoards() {
  const res = await apiClient.get("/boards");
  return res.data.boards;
}

export async function createBoard(name) {
  const res = await apiClient.post("/boards", { name });
  return res.data.board;
}

export async function fetchBoardDetail(boardId) {
  const res = await apiClient.get(`/boards/${boardId}`);
  return res.data; // { board, my_role, members }
}

export async function renameBoard(boardId, name) {
  const res = await apiClient.patch(`/boards/${boardId}`, { name });
  return res.data.board;
}

export async function deleteBoard(boardId) {
  const res = await apiClient.delete(`/boards/${boardId}`);
  return res.data;
}

export async function addBoardMember(boardId, { email, role }) {
  const res = await apiClient.post(`/boards/${boardId}/members`, { email, role });
  return res.data.member;
}

export async function updateBoardMemberRole(boardId, userId, role) {
  const res = await apiClient.patch(`/boards/${boardId}/members/${userId}`, { role });
  return res.data.member;
}

export async function removeBoardMember(boardId, userId) {
  const res = await apiClient.delete(`/boards/${boardId}/members/${userId}`);
  return res.data;
}
