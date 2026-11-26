import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  createBoard,
  deleteBoard,
  fetchBoards,
  renameBoard,
} from "../api/boardsApi";
import { extractApiError } from "../api/client";
import BoardFormModal from "../components/boards/BoardFormModal";
import ConfirmModal from "../components/common/ConfirmModal";
import EmptyState from "../components/common/EmptyState";
import ErrorBanner from "../components/common/ErrorBanner";
import { BoardsSkeleton } from "../components/common/LoadingSkeleton";
import Navbar from "../components/layout/Navbar";
import { useToast } from "../context/ToastContext";

const ROLE_STYLES = {
  owner: "bg-indigo-100 text-indigo-800 border-indigo-200 dark:bg-indigo-950 dark:text-indigo-300 dark:border-indigo-800",
  editor: "bg-emerald-100 text-emerald-800 border-emerald-200 dark:bg-emerald-950 dark:text-emerald-300 dark:border-emerald-800",
  viewer: "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
};

export default function BoardsPage() {
  const { showToast } = useToast();
  const [boards, setBoards] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [createOpen, setCreateOpen] = useState(false);
  const [boardToRename, setBoardToRename] = useState(null);
  const [boardToDelete, setBoardToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadBoards = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const list = await fetchBoards();
      setBoards(list);
    } catch (err) {
      setError(extractApiError(err, "Could not load your boards."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBoards();
  }, [loadBoards]);

  async function handleCreateBoard(name) {
    const created = await createBoard(name);
    setBoards((prev) => [created, ...prev]);
    showToast(`Created board "${created.name}".`, { type: "success" });
  }

  async function handleRenameBoard(name) {
    if (!boardToRename) return;
    const updated = await renameBoard(boardToRename.id, name);
    setBoards((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
    showToast(`Renamed board to "${updated.name}".`, { type: "success" });
  }

  async function handleConfirmDelete() {
    if (!boardToDelete) return;
    setDeleting(true);
    try {
      await deleteBoard(boardToDelete.id);
      setBoards((prev) => prev.filter((b) => b.id !== boardToDelete.id));
      showToast(`Deleted "${boardToDelete.name}".`, { type: "info" });
      setBoardToDelete(null);
    } catch (err) {
      showToast(extractApiError(err, "Could not delete board."), { type: "error" });
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="min-h-screen overflow-x-hidden bg-slate-50 dark:bg-slate-950">
      <Navbar />

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 sm:py-8">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
              Your Boards
            </h1>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
              Select a workspace or create a new Kanban board for your team.
            </p>
          </div>

          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            className="min-h-[44px] rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 focus-visible:ring-offset-2"
          >
            + New Board
          </button>
        </div>

        {error && (
          <div className="mb-6">
            <ErrorBanner message={error} onRetry={loadBoards} />
          </div>
        )}

        {loading ? (
          <BoardsSkeleton />
        ) : boards.length === 0 ? (
          <EmptyState
            title="No boards yet"
            description="Create your first board to start organizing tasks with your teammates."
            actionLabel="Create your first board"
            onAction={() => setCreateOpen(true)}
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {boards.map((board) => (
              <article
                key={board.id}
                className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700"
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <h2 className="text-lg font-semibold text-slate-900 break-words dark:text-slate-100">
                      {board.name}
                    </h2>
                    <span
                      className={`shrink-0 rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize ${
                        ROLE_STYLES[board.my_role] || ROLE_STYLES.viewer
                      }`}
                    >
                      {board.my_role}
                    </span>
                  </div>

                  <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs font-medium text-slate-500 dark:text-slate-400">
                    <span>
                      {board.task_count} {board.task_count === 1 ? "task" : "tasks"}
                    </span>
                    <span>
                      {board.member_count} {board.member_count === 1 ? "member" : "members"}
                    </span>
                  </div>
                </div>

                <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4 dark:border-slate-800">
                  <Link
                    to={`/boards/${board.id}`}
                    className="flex min-h-[42px] flex-1 items-center justify-center rounded-xl bg-indigo-50 px-3.5 py-2 text-sm font-semibold text-indigo-700 transition hover:bg-indigo-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:bg-indigo-950 dark:text-indigo-300 dark:hover:bg-indigo-900/70"
                  >
                    Open board
                  </Link>

                  {board.my_role === "owner" && (
                    <>
                      <button
                        type="button"
                        onClick={() => setBoardToRename(board)}
                        className="min-h-[42px] rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                      >
                        Rename
                      </button>
                      <button
                        type="button"
                        onClick={() => setBoardToDelete(board)}
                        aria-label={`Delete ${board.name}`}
                        className="min-h-[42px] rounded-xl border border-rose-200 px-3 py-2 text-xs font-semibold text-rose-700 transition hover:bg-rose-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-600 dark:border-rose-800 dark:text-rose-400 dark:hover:bg-rose-950/60"
                      >
                        Delete
                      </button>
                    </>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}
      </main>

      <BoardFormModal
        isOpen={createOpen}
        mode="create"
        onSubmit={handleCreateBoard}
        onClose={() => setCreateOpen(false)}
      />

      <BoardFormModal
        isOpen={Boolean(boardToRename)}
        mode="rename"
        initialName={boardToRename?.name || ""}
        onSubmit={handleRenameBoard}
        onClose={() => setBoardToRename(null)}
      />

      <ConfirmModal
        isOpen={Boolean(boardToDelete)}
        title="Delete board?"
        message={
          boardToDelete
            ? `Permanently delete "${boardToDelete.name}" and all of its tasks? This cannot be undone.`
            : ""
        }
        confirmLabel="Delete board"
        busy={deleting}
        onConfirm={handleConfirmDelete}
        onCancel={() => setBoardToDelete(null)}
      />
    </div>
  );
}
