import {
  closestCorners,
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  TouchSensor,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import { sortableKeyboardCoordinates } from "@dnd-kit/sortable";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { deleteBoard, fetchBoardDetail, renameBoard } from "../api/boardsApi";
import { extractApiError } from "../api/client";
import { deleteTask, fetchBoardTasks, moveTask, updateTask } from "../api/tasksApi";
import BoardDashboard from "../components/analytics/BoardDashboard";
import BoardFormModal from "../components/boards/BoardFormModal";
import MembersModal from "../components/boards/MembersModal";
import ConfirmModal from "../components/common/ConfirmModal";
import EmptyState from "../components/common/EmptyState";
import ErrorBanner from "../components/common/ErrorBanner";
import { KanbanSkeleton } from "../components/common/LoadingSkeleton";
import Navbar from "../components/layout/Navbar";
import KanbanColumn from "../components/tasks/KanbanColumn";
import TaskCard, { STATUS_OPTIONS } from "../components/tasks/TaskCard";
import TaskDetailDrawer from "../components/tasks/TaskDetailDrawer";
import TaskFormPanel from "../components/tasks/TaskFormPanel";
import TaskListView from "../components/tasks/TaskListView";
import { useAuth } from "../context/AuthContext";
import { useSocket } from "../context/SocketContext";
import { useToast } from "../context/ToastContext";

function computeOptimisticMove(tasks, movedTask, targetStatus, targetPosition) {
  const byColumn = { todo: [], in_progress: [], review: [], done: [] };
  for (const t of tasks) {
    if (t.id !== movedTask.id && byColumn[t.status]) {
      byColumn[t.status].push(t);
    }
  }
  for (const key of Object.keys(byColumn)) {
    byColumn[key].sort((a, b) => a.position - b.position || a.id - b.id);
  }

  const dest = byColumn[targetStatus] || [];
  const clamped = Math.max(0, Math.min(targetPosition, dest.length));
  dest.splice(clamped, 0, { ...movedTask, status: targetStatus, position: clamped });
  byColumn[targetStatus] = dest;

  const next = [];
  for (const key of Object.keys(byColumn)) {
    byColumn[key].forEach((item, idx) => {
      next.push({ ...item, position: idx });
    });
  }
  return next;
}

export default function BoardWorkspacePage() {
  const { boardId } = useParams();
  const numericBoardId = Number(boardId);
  const navigate = useNavigate();
  const { user } = useAuth();
  const { socket, connectionState, reconnectEpoch } = useSocket();
  const { showToast } = useToast();

  const [board, setBoard] = useState(null);
  const [myRole, setMyRole] = useState("viewer");
  const [members, setMembers] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState("");

  const [activeView, setActiveView] = useState("kanban"); // kanban | list | dashboard
  const [dataRefreshKey, setDataRefreshKey] = useState(0);

  const [activeDragTask, setActiveDragTask] = useState(null);
  const [detailTaskId, setDetailTaskId] = useState(null);
  const [membersModalOpen, setMembersModalOpen] = useState(false);
  const [renameModalOpen, setRenameModalOpen] = useState(false);
  const [deleteBoardOpen, setDeleteBoardOpen] = useState(false);
  const [deletingBoard, setDeletingBoard] = useState(false);

  const [taskPanelOpen, setTaskPanelOpen] = useState(false);
  const [editingTask, setEditingTask] = useState(null);
  const [defaultTaskStatus, setDefaultTaskStatus] = useState("todo");
  const [taskToDelete, setTaskToDelete] = useState(null);
  const [deletingTask, setDeletingTask] = useState(false);

  const prevReconnectEpochRef = useRef(reconnectEpoch);

  const isOwner = myRole === "owner";
  const canEdit = myRole === "owner" || myRole === "editor";

  const detailTask = useMemo(
    () => (detailTaskId ? tasks.find((t) => t.id === detailTaskId) || null : null),
    [detailTaskId, tasks]
  );

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 180, tolerance: 8 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates })
  );

  const loadWorkspace = useCallback(
    async ({ silent = false } = {}) => {
      if (!silent) {
        setLoading(true);
      }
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
        setDataRefreshKey((k) => k + 1);
      } catch (err) {
        if (err.response?.status === 404) {
          setNotFound(true);
        } else {
          setError(extractApiError(err, "Unable to load board."));
        }
      } finally {
        if (!silent) {
          setLoading(false);
        }
      }
    },
    [boardId]
  );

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

  // Apply task updates only if version is newer than what we already hold
  const applyIncomingTask = useCallback((incomingTask, affectedPositions = null) => {
    setTasks((prev) => {
      const existing = prev.find((t) => t.id === incomingTask.id);
      if (existing && incomingTask.version <= existing.version) {
        return prev;
      }

      let next = existing
        ? prev.map((t) => (t.id === incomingTask.id ? incomingTask : t))
        : [...prev, incomingTask];

      if (Array.isArray(affectedPositions)) {
        const posMap = new Map(affectedPositions.map((p) => [p.id, p]));
        next = next.map((t) => {
          const updatedPos = posMap.get(t.id);
          return updatedPos
            ? { ...t, status: updatedPos.status, position: updatedPos.position }
            : t;
        });
      }
      return next;
    });
    setDataRefreshKey((k) => k + 1);
  }, []);

  // Join Socket.IO room and subscribe to board real-time events
  useEffect(() => {
    if (!socket || !numericBoardId || notFound) return undefined;

    socket.emit("join_board", { board_id: numericBoardId });

    const onTaskCreated = (payload) => {
      if (payload?.board_id !== numericBoardId || !payload.task) return;
      applyIncomingTask(payload.task);
    };

    const onTaskUpdated = (payload) => {
      if (payload?.board_id !== numericBoardId || !payload.task) return;
      applyIncomingTask(payload.task);
    };

    const onTaskMoved = (payload) => {
      if (payload?.board_id !== numericBoardId || !payload.task) return;
      applyIncomingTask(payload.task, payload.affected_positions);
    };

    const onTaskDeleted = (payload) => {
      if (payload?.board_id !== numericBoardId) return;
      setTasks((prev) => prev.filter((t) => t.id !== payload.task_id));
      setDetailTaskId((prevId) => (prevId === payload.task_id ? null : prevId));
      setDataRefreshKey((k) => k + 1);
    };

    const onBoardUpdated = (payload) => {
      if (payload?.board?.id !== numericBoardId) return;
      setBoard((prev) => (prev ? { ...prev, ...payload.board } : payload.board));
    };

    const onBoardDeleted = (payload) => {
      if (payload?.board_id !== numericBoardId) return;
      showToast("This board was deleted by its owner.", { type: "info" });
      navigate("/boards", { replace: true });
    };

    const onMemberUpdated = (payload) => {
      if (payload?.board_id !== numericBoardId) return;
      if (payload.action === "added" && payload.member) {
        setMembers((prev) =>
          prev.some((m) => m.user_id === payload.member.user_id)
            ? prev
            : [...prev, payload.member]
        );
      } else if (payload.action === "updated" && payload.member) {
        setMembers((prev) =>
          prev.map((m) => (m.user_id === payload.member.user_id ? payload.member : m))
        );
        if (user && payload.member.user_id === user.id) {
          setMyRole(payload.member.role);
        }
      } else if (payload.action === "removed") {
        setMembers((prev) => prev.filter((m) => m.user_id !== payload.user_id));
        setTasks((prev) =>
          prev.map((t) =>
            t.assignee_id === payload.user_id ? { ...t, assignee_id: null, assignee: null } : t
          )
        );
      }
      setDataRefreshKey((k) => k + 1);
    };

    const onAccessRevoked = (payload) => {
      if (payload?.board_id !== numericBoardId) return;
      showToast("Your access to this board was removed.", { type: "warning" });
      navigate("/boards", { replace: true });
    };

    socket.on("task:created", onTaskCreated);
    socket.on("task:updated", onTaskUpdated);
    socket.on("task:moved", onTaskMoved);
    socket.on("task:deleted", onTaskDeleted);
    socket.on("board:updated", onBoardUpdated);
    socket.on("board:deleted", onBoardDeleted);
    socket.on("member:updated", onMemberUpdated);
    socket.on("board:access_revoked", onAccessRevoked);

    return () => {
      socket.emit("leave_board", { board_id: numericBoardId });
      socket.off("task:created", onTaskCreated);
      socket.off("task:updated", onTaskUpdated);
      socket.off("task:moved", onTaskMoved);
      socket.off("task:deleted", onTaskDeleted);
      socket.off("board:updated", onBoardUpdated);
      socket.off("board:deleted", onBoardDeleted);
      socket.off("member:updated", onMemberUpdated);
      socket.off("board:access_revoked", onAccessRevoked);
    };
  }, [socket, numericBoardId, notFound, applyIncomingTask, navigate, showToast, user]);

  // After reconnecting, rejoin room and reload board to recover missed changes
  useEffect(() => {
    if (reconnectEpoch > prevReconnectEpochRef.current) {
      prevReconnectEpochRef.current = reconnectEpoch;
      if (socket && numericBoardId && !notFound) {
        socket.emit("join_board", { board_id: numericBoardId });
        loadWorkspace({ silent: true });
      }
    }
  }, [reconnectEpoch, socket, numericBoardId, notFound, loadWorkspace]);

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
    applyIncomingTask(savedTask);
  }

  function handleDragStart(event) {
    const dragged = event.active?.data?.current?.task || null;
    setActiveDragTask(dragged);
  }

  async function handleDragEnd(event) {
    setActiveDragTask(null);
    if (!canEdit) return;

    const { active, over } = event;
    if (!over) return;

    const draggedTask = tasks.find((t) => t.id === active.id);
    if (!draggedTask) return;

    let targetStatus = draggedTask.status;
    let targetPosition = draggedTask.position;

    const overData = over.data?.current;
    if (overData?.type === "column") {
      targetStatus = overData.status;
      const colTasks = tasksByStatus[targetStatus] || [];
      targetPosition =
        targetStatus === draggedTask.status
          ? Math.max(0, colTasks.length - 1)
          : colTasks.length;
    } else if (overData?.type === "task") {
      const overTask = overData.task;
      targetStatus = overTask.status;
      const colTasks = tasksByStatus[targetStatus] || [];
      const overIndex = colTasks.findIndex((t) => t.id === overTask.id);
      targetPosition = overIndex >= 0 ? overIndex : colTasks.length;
    } else {
      return;
    }

    if (draggedTask.status === targetStatus && draggedTask.position === targetPosition) {
      return;
    }

    const previousTasks = tasks;
    const optimisticTasks = computeOptimisticMove(
      previousTasks,
      draggedTask,
      targetStatus,
      targetPosition
    );
    setTasks(optimisticTasks);

    try {
      const res = await moveTask(boardId, draggedTask.id, {
        status: targetStatus,
        position: targetPosition,
        version: draggedTask.version,
      });
      applyIncomingTask(res.task, res.affected_positions);
    } catch (err) {
      setTasks(previousTasks);
      if (err.response?.status === 409 && err.response?.data?.task) {
        loadWorkspace({ silent: true });
        showToast("Someone else changed this task. Reloaded the latest board state.", {
          type: "warning",
          duration: 5500,
        });
      } else {
        showToast(extractApiError(err, "Could not move task. Reverted to previous position."), {
          type: "error",
        });
      }
    }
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
      setDetailTaskId((prevId) => (prevId === taskToDelete.id ? null : prevId));
      setDataRefreshKey((k) => k + 1);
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
    setDataRefreshKey((k) => k + 1);
  }

  if (notFound) {
    return (
      <div className="min-h-screen overflow-x-hidden bg-slate-50 dark:bg-slate-950">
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

  const connectionBadge =
    connectionState === "live"
      ? {
          wrapper:
            "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-300",
          dot: "bg-emerald-500",
          label: "Live",
        }
      : {
          wrapper:
            "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-300",
          dot: "bg-amber-500 animate-pulse",
          label: "Reconnecting",
        };

  return (
    <div className="min-h-screen overflow-x-hidden bg-slate-50 dark:bg-slate-950">
      <Navbar />

      <main className="mx-auto max-w-7xl px-4 py-5 sm:px-6 sm:py-7">
        {/* Header */}
        <div className="mb-5 flex flex-col gap-4 border-b border-slate-200 pb-5 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            <Link
              to="/boards"
              className="inline-flex items-center gap-1 rounded-lg text-xs font-semibold text-indigo-600 hover:text-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:text-indigo-400"
            >
              ← Back to boards
            </Link>
            <div className="mt-1 flex flex-wrap items-center gap-2.5">
              <h1 className="truncate text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
                {board ? board.name : "Loading board..."}
              </h1>
              {board && (
                <>
                  <span className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold capitalize text-indigo-700 dark:border-indigo-800 dark:bg-indigo-950 dark:text-indigo-300">
                    {myRole}
                  </span>
                  <span
                    role="status"
                    aria-live="polite"
                    className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${connectionBadge.wrapper}`}
                  >
                    <span className={`h-2 w-2 rounded-full ${connectionBadge.dot}`} />
                    {connectionBadge.label}
                  </span>
                </>
              )}
            </div>
          </div>

          {board && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setMembersModalOpen(true)}
                className="min-h-[44px] rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                Members ({members.length})
              </button>

              {isOwner && (
                <>
                  <button
                    type="button"
                    onClick={() => setRenameModalOpen(true)}
                    className="min-h-[44px] rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    Rename
                  </button>
                  <button
                    type="button"
                    onClick={() => setDeleteBoardOpen(true)}
                    className="min-h-[44px] rounded-xl border border-rose-200 bg-white px-3.5 py-2 text-sm font-semibold text-rose-700 transition hover:bg-rose-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-600 dark:border-rose-800 dark:bg-slate-900 dark:text-rose-400 dark:hover:bg-rose-950/60"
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

        {/* View switcher */}
        {board && (
          <div className="mb-5 flex flex-wrap gap-2" role="tablist" aria-label="Board views">
            {[
              { id: "kanban", label: "Kanban" },
              { id: "list", label: "List View" },
              { id: "dashboard", label: "Dashboard" },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={activeView === tab.id}
                onClick={() => setActiveView(tab.id)}
                className={`min-h-[40px] rounded-xl px-4 py-2 text-sm font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 ${
                  activeView === tab.id
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        )}

        {error && (
          <div className="mb-5">
            <ErrorBanner message={error} onRetry={() => loadWorkspace()} />
          </div>
        )}

        {loading ? (
          <KanbanSkeleton />
        ) : activeView === "list" ? (
          <TaskListView
            boardId={boardId}
            members={members}
            canEdit={canEdit}
            refreshKey={dataRefreshKey}
            onSelectTask={(t) => setDetailTaskId(t.id)}
            onEditTask={openEditTask}
            onDeleteTask={setTaskToDelete}
          />
        ) : activeView === "dashboard" ? (
          <BoardDashboard
            boardId={boardId}
            refreshKey={dataRefreshKey}
            onSelectTask={(t) => setDetailTaskId(t.id)}
          />
        ) : tasks.length === 0 ? (
          <EmptyState
            title="This board has no tasks yet"
            description={
              canEdit
                ? "Create your first task and drag cards or use the status dropdown across To Do, In Progress, Review, and Done."
                : "You have read-only viewer access. Tasks added by editors will appear here."
            }
            actionLabel={canEdit ? "Create first task" : undefined}
            onAction={canEdit ? () => openCreateTask("todo") : undefined}
          />
        ) : (
          <DndContext
            sensors={sensors}
            collisionDetection={closestCorners}
            onDragStart={handleDragStart}
            onDragCancel={() => setActiveDragTask(null)}
            onDragEnd={handleDragEnd}
          >
            {/* Mobile: horizontal column swipe container; Desktop (lg+): 4-column grid */}
            <div className="-mx-4 px-4 lg:mx-0 lg:px-0">
              <p className="mb-2 text-xs font-medium text-slate-500 dark:text-slate-400 lg:hidden">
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
                    onOpenDetails={(t) => setDetailTaskId(t.id)}
                    onEditTask={openEditTask}
                    onDeleteTask={setTaskToDelete}
                  />
                ))}
              </div>
            </div>

            <DragOverlay>
              {activeDragTask ? (
                <div className="w-72">
                  <TaskCard task={activeDragTask} canEdit={false} isDragOverlay />
                </div>
              ) : null}
            </DragOverlay>
          </DndContext>
        )}
      </main>

      <TaskDetailDrawer
        isOpen={Boolean(detailTask)}
        boardId={boardId}
        task={detailTask}
        myRole={myRole}
        onEditTask={openEditTask}
        onClose={() => setDetailTaskId(null)}
      />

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
