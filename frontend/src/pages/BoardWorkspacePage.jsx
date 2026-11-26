import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { deleteBoard, fetchBoardDetail, renameBoard } from "../api/boardsApi";
import { extractApiError } from "../api/client";
import { deleteTask, fetchBoardTasks, updateTask } from "../api/tasksApi";
import BoardFormModal from "../components/boards/BoardFormModal";
import MembersModal from "../components/boards/MembersModal";
import ConfirmModal from "../components/common/ConfirmModal";
import EmptyState from "../components/common/EmptyState";
import ErrorBanner from "../components/common/ErrorBanner";
import { KanbanSkeleton } from "../components/common/LoadingSkeleton";
import Navbar from "../components/layout/Navbar";
import KanbanColumn from "../components/tasks/KanbanColumn";
import { STATUS_OPTIONS } from "../components/tasks/TaskCard";
import TaskFormPanel from "../components/tasks/TaskFormPanel";
import { useToast } from "../context/ToastContext";

export default function BoardWorkspacePage() {
  const { boardId } = useParams();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [board, setBoard] = useState(null);
  const [myRole, setMyRole] = useState("viewer");
  const [members, setMembers] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState("");

  const [membersModalOpen, setMembersModalOpen] = useState(false);
  const [renameModalOpen, setRenameModalOpen] = useState(false);
  const [deleteBoardOpen, setDeleteBoardOpen] = useState(false);
  const [deletingBoard, setDeletingBoard] = useState(false);

  const [taskPanelOpen, setTaskPanelOpen] = useState(false);
  const [editingTask, setEditingTask] = useState(null);
  const [defaultTaskStatus, setDefaultTaskStatus] = useState("todo");
  const [taskToDelete, setTaskToDelete] = useState(null);
  const [deletingTask, setDeletingTask] = useState(false);

  const isOwner = myRole === "owner";
  const canEdit = myRole === "owner" || myRole === "editor";

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError("");
    setNotFound(false);
    try {
      const [detail, tasksRes] = await Promise.all([
        fetchBoardDetail(boardId),
        fetchBoardTasks(boardId),
      ]);
      setBoard(detail.board);
      setMyRole(detail.my_role);
      setMembers(detail.members);
      setTasks(tasksRes.items);
    } catch (err) {
      if (err.response?.status === 404) {
        setNotFound(true);
      } else {
        setError(extractApiError(err, "Unable to load board."));
      }
    } finally {
      setLoading(false);
    }
  }, [boardId]);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  const tasksByStatus = useMemo(() => {
    const grouped = { todo: [], in_progress: [], review: [], done: [] };
    for (const task of tasks) {
      if (grouped[task.status]) {
        grouped[task.status].push(task);
      }
    }
    for (const key of Object.keys(grouped)) {
      grouped[key].sort((a, b) => a.position - b.position || a.id - b.id);
    }
    return grouped;
  }, [tasks]);

  function openCreateTask(statusKey = "todo") {
    setEditingTask(null);
    setDefaultTaskStatus(statusKey);
    setTaskPanelOpen(true);
  }

  function openEditTask(task) {
    setEditingTask(task);
    setDefaultTaskStatus(task.status);
    setTaskPanelOpen(true);
  }

  function upsertTaskInState(savedTask) {
    setTasks((prev) => {
      const exists = prev.some((t) => t.id === savedTask.id);
      if (!exists) return [...prev, savedTask];
      return prev.map((t) => (t.id === savedTask.id ? savedTask : t));
    });
  }

  async function handleStatusDropdownChange(task, newStatus) {
    try {
      const updated = await updateTask(boardId, task.id, {
        status: newStatus,
        version: task.version,
      });
      upsertTaskInState(updated);
      showToast(`Moved "${updated.title}" to ${newStatus.replace("_", " ")}.`, {
        type: "success",
      });
    } catch (err) {
      if (err.response?.status === 409 && err.response?.data?.task) {
        const latest = err.response.data.task;
        upsertTaskInState(latest);
        showToast("Someone else changed this task. Loaded the latest version.", {
          type: "warning",
          duration: 5500,
        });
      } else {
        showToast(extractApiError(err, "Could not update task status."), { type: "error" });
      }
    }
  }

  async function handleConfirmDeleteTask() {
    if (!taskToDelete) return;
    setDeletingTask(true);
    try {
      await deleteTask(boardId, taskToDelete.id);
      setTasks((prev) => prev.filter((t) => t.id !== taskToDelete.id));
      showToast(`Deleted "${taskToDelete.title}".`, { type: "info" });
      setTaskToDelete(null);
    } catch (err) {
      showToast(extractApiError(err, "Could not delete task."), { type: "error" });
    } finally {
      setDeletingTask(false);
    }
  }

  async function handleRenameBoard(name) {
    const updated = await renameBoard(boardId, name);
    setBoard(updated);
    showToast(`Renamed board to "${updated.name}".`, { type: "success" });
  }

  async function handleConfirmDeleteBoard() {
    setDeletingBoard(true);
    try {
      await deleteBoard(boardId);
      showToast(`Deleted board "${board?.name}".`, { type: "info" });
      navigate("/boards", { replace: true });
    } catch (err) {
      showToast(extractApiError(err, "Could not delete board."), { type: "error" });
      setDeletingBoard(false);
    }
  }

  function handleMembersChanged(updatedMembers, removedUserId) {
    setMembers(updatedMembers);
    if (removedUserId) {
      setTasks((prev) =>
        prev.map((t) =>
          t.assignee_id === removedUserId ? { ...t, assignee_id: null, assignee: null } : t
        )
      );
    }
  }

  if (notFound) {
    return (
      <div className="min-h-screen overflow-x-hidden bg-slate-50">
        <Navbar />
        <main className="mx-auto max-w-xl px-4 py-16 text-center">
          <EmptyState
            title="Board not found"
            description="This board does not exist or you do not have access to it."
            actionLabel="Back to Boards"
            onAction={() => navigate("/boards")}
          />
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen overflow-x-hidden bg-slate-50">
      <Navbar />

      <main className="mx-auto max-w-7xl px-4 py-5 sm:px-6 sm:py-7">
        {/* Header */}
        <div className="mb-5 flex flex-col gap-4 border-b border-slate-200 pb-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            <Link
              to="/boards"
              className="inline-flex items-center gap-1 rounded-lg text-xs font-semibold text-indigo-600 hover:text-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600"
            >
              ← Back to boards
            </Link>
            <div className="mt-1 flex flex-wrap items-center gap-2.5">
              <h1 className="truncate text-2xl font-bold tracking-tight text-slate-900">
                {board ? board.name : "Loading board..."}
              </h1>
              {board && (
                <span className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold capitalize text-indigo-700">
                  {myRole}
                </span>
              )}
            </div>
          </div>

          {board && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setMembersModalOpen(true)}
                className="min-h-[44px] rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600"
              >
                Members ({members.length})
              </button>

              {isOwner && (
                <>
                  <button
                    type="button"
                    onClick={() => setRenameModalOpen(true)}
                    className="min-h-[44px] rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600"
                  >
                    Rename
                  </button>
                  <button
                    type="button"
                    onClick={() => setDeleteBoardOpen(true)}
                    className="min-h-[44px] rounded-xl border border-rose-200 bg-white px-3.5 py-2 text-sm font-semibold text-rose-700 transition hover:bg-rose-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-600"
                  >
                    Delete
                  </button>
                </>
              )}

              {canEdit && (
                <button
                  type="button"
                  onClick={() => openCreateTask("todo")}
                  className="min-h-[44px] rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 focus-visible:ring-offset-2"
                >
                  + New Task
                </button>
              )}
            </div>
          )}
        </div>

        {error && (
          <div className="mb-5">
            <ErrorBanner message={error} onRetry={loadWorkspace} />
          </div>
        )}

        {loading ? (
          <KanbanSkeleton />
        ) : tasks.length === 0 ? (
          <EmptyState
            title="This board has no tasks yet"
            description={
              canEdit
                ? "Create your first task and move it across To Do, In Progress, Review, and Done."
                : "You have read-only viewer access. Tasks added by editors will appear here."
            }
            actionLabel={canEdit ? "Create first task" : undefined}
            onAction={canEdit ? () => openCreateTask("todo") : undefined}
          />
        ) : (
          /* Mobile: horizontal column swipe container; Desktop (lg+): 4-column grid */
          <div className="-mx-4 px-4 lg:mx-0 lg:px-0">
            <p className="mb-2 text-xs font-medium text-slate-500 lg:hidden">
              Swipe horizontally to view columns
            </p>
            <div className="flex snap-x snap-mandatory gap-4 overflow-x-auto pb-4 lg:grid lg:grid-cols-4 lg:overflow-x-visible lg:pb-0">
              {STATUS_OPTIONS.map((col) => (
                <KanbanColumn
                  key={col.value}
                  statusKey={col.value}
                  title={col.label}
                  tasks={tasksByStatus[col.value]}
                  canEdit={canEdit}
                  onAddTask={openCreateTask}
                  onStatusChange={handleStatusDropdownChange}
                  onEditTask={openEditTask}
                  onDeleteTask={setTaskToDelete}
                />
              ))}
            </div>
          </div>
        )}
      </main>

      <MembersModal
        isOpen={membersModalOpen}
        boardId={boardId}
        members={members}
        isOwner={isOwner}
        onMembersChanged={handleMembersChanged}
        onClose={() => setMembersModalOpen(false)}
      />

      <BoardFormModal
        isOpen={renameModalOpen}
        mode="rename"
        initialName={board?.name || ""}
        onSubmit={handleRenameBoard}
        onClose={() => setRenameModalOpen(false)}
      />

      <ConfirmModal
        isOpen={deleteBoardOpen}
        title="Delete board?"
        message={
          board
            ? `Permanently delete "${board.name}" and all of its tasks? This cannot be undone.`
            : ""
        }
        confirmLabel="Delete board"
        busy={deletingBoard}
        onConfirm={handleConfirmDeleteBoard}
        onCancel={() => setDeleteBoardOpen(false)}
      />

      <TaskFormPanel
        isOpen={taskPanelOpen}
        boardId={boardId}
        task={editingTask}
        defaultStatus={defaultTaskStatus}
        members={members}
        onSaved={upsertTaskInState}
        onConflictLatest={(latest) => {
          upsertTaskInState(latest);
          setEditingTask(latest);
        }}
        onClose={() => setTaskPanelOpen(false)}
      />

      <ConfirmModal
        isOpen={Boolean(taskToDelete)}
        title="Delete task?"
        message={
          taskToDelete
            ? `Delete "${taskToDelete.title}"? This action cannot be undone.`
            : ""
        }
        confirmLabel="Delete task"
        busy={deletingTask}
        onConfirm={handleConfirmDeleteTask}
        onCancel={() => setTaskToDelete(null)}
      />
    </div>
  );
}
