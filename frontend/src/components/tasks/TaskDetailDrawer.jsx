import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import {
  createComment,
  deleteComment,
  fetchComments,
  fetchTaskActivity,
} from "../../api/extrasApi";
import { useAuth } from "../../context/AuthContext";
import { useSocket } from "../../context/SocketContext";
import { useToast } from "../../context/ToastContext";
import ErrorBanner from "../common/ErrorBanner";

function formatDateTime(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function describeActivity(entry) {
  const details = entry.details || {};
  switch (entry.action) {
    case "task_created":
      return `created this task in ${(details.status || "todo").replace("_", " ")}`;
    case "status_changed":
      return `changed status from ${(details.from || "").replace("_", " ")} to ${(details.to || "").replace("_", " ")}`;
    case "priority_changed":
      return `changed priority from ${details.from || ""} to ${details.to || ""}`;
    case "assigned":
      return `assigned this task to ${details.assignee_name || `user #${details.assignee_id}`}`;
    case "unassigned":
      return "unassigned this task";
    case "due_date_changed":
      return details.to ? `updated due date to ${formatDateTime(details.to)}` : "cleared due date";
    case "edited":
      return `updated ${(details.fields || ["details"]).join(", ")}`;
    case "task_moved":
      return `reordered task in ${(details.status || "").replace("_", " ")}`;
    case "comment_added":
      return "added a comment";
    default:
      return entry.action.replace(/_/g, " ");
  }
}

export default function TaskDetailDrawer({
  isOpen,
  boardId,
  task,
  myRole,
  onEditTask,
  onClose,
}) {
  const { user } = useAuth();
  const { socket } = useSocket();
  const { showToast } = useToast();

  const [activeTab, setActiveTab] = useState("comments");
  const [comments, setComments] = useState([]);
  const [activities, setActivities] = useState([]);
  const [loadingComments, setLoadingComments] = useState(false);
  const [loadingActivity, setLoadingActivity] = useState(false);
  const [error, setError] = useState("");

  const [commentBody, setCommentBody] = useState("");
  const [submittingComment, setSubmittingComment] = useState(false);
  const [deletingCommentId, setDeletingCommentId] = useState(null);

  const isOwner = myRole === "owner";
  const canEdit = myRole === "owner" || myRole === "editor";

  const loadComments = useCallback(async () => {
    if (!task) return;
    setLoadingComments(true);
    setError("");
    try {
      const items = await fetchComments(boardId, task.id);
      setComments(items);
    } catch (err) {
      setError(extractApiError(err, "Could not load comments."));
    } finally {
      setLoadingComments(false);
    }
  }, [boardId, task]);

  const loadActivity = useCallback(async () => {
    if (!task) return;
    setLoadingActivity(true);
    setError("");
    try {
      const data = await fetchTaskActivity(boardId, task.id);
      setActivities(data.items);
    } catch (err) {
      setError(extractApiError(err, "Could not load activity log."));
    } finally {
      setLoadingActivity(false);
    }
  }, [boardId, task]);

  useEffect(() => {
    if (!isOpen || !task) return;
    setActiveTab("comments");
    setCommentBody("");
    loadComments();
    loadActivity();
  }, [isOpen, task?.id, loadComments, loadActivity]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!socket || !isOpen || !task) return undefined;

    const onCommentCreated = (payload) => {
      if (payload?.task_id !== task.id || !payload.comment) return;
      setComments((prev) =>
        prev.some((c) => c.id === payload.comment.id) ? prev : [...prev, payload.comment]
      );
      loadActivity();
    };

    const onCommentDeleted = (payload) => {
      if (payload?.task_id !== task.id) return;
      setComments((prev) => prev.filter((c) => c.id !== payload.comment_id));
    };

    const onTaskChanged = (payload) => {
      if (payload?.task?.id === task.id) {
        loadActivity();
      }
    };

    socket.on("comment:created", onCommentCreated);
    socket.on("comment:deleted", onCommentDeleted);
    socket.on("task:updated", onTaskChanged);
    socket.on("task:moved", onTaskChanged);

    return () => {
      socket.off("comment:created", onCommentCreated);
      socket.off("comment:deleted", onCommentDeleted);
      socket.off("task:updated", onTaskChanged);
      socket.off("task:moved", onTaskChanged);
    };
  }, [socket, isOpen, task?.id, loadActivity]);

  if (!isOpen || !task) return null;

  async function handleAddComment(e) {
    e.preventDefault();
    const trimmed = commentBody.trim();
    if (!trimmed) return;
    setSubmittingComment(true);
    setError("");
    try {
      const created = await createComment(boardId, task.id, trimmed);
      setComments((prev) => (prev.some((c) => c.id === created.id) ? prev : [...prev, created]));
      setCommentBody("");
      loadActivity();
      showToast("Comment posted.", { type: "success" });
    } catch (err) {
      setError(extractApiError(err, "Could not post comment."));
    } finally {
      setSubmittingComment(false);
    }
  }

  async function handleDeleteComment(commentId) {
    setDeletingCommentId(commentId);
    setError("");
    try {
      await deleteComment(boardId, task.id, commentId);
      setComments((prev) => prev.filter((c) => c.id !== commentId));
      showToast("Comment deleted.", { type: "info" });
    } catch (err) {
      showToast(extractApiError(err, "Could not delete comment."), { type: "error" });
    } finally {
      setDeletingCommentId(null);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/50"
      role="dialog"
      aria-modal="true"
      aria-labelledby="task-detail-title"
    >
      <div className="flex h-full w-full flex-col bg-white shadow-2xl dark:bg-slate-900 sm:max-w-xl">
        {/* Header */}
        <div className="flex items-start justify-between gap-3 border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
              <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 capitalize text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                {task.status.replace("_", " ")}
              </span>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 capitalize text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                {task.priority} priority
              </span>
              <span className="text-slate-400">v{task.version}</span>
            </div>
            <h2
              id="task-detail-title"
              className="mt-1.5 text-lg font-bold text-slate-900 break-words dark:text-slate-100"
            >
              {task.title}
            </h2>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {canEdit && (
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onEditTask(task);
                }}
                className="min-h-[40px] rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                Edit
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close task details"
              className="flex h-10 w-10 items-center justify-center rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              ✕
            </button>
          </div>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto px-5 py-4">
          {task.description ? (
            <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700 break-words dark:text-slate-300">
              {task.description}
            </p>
          ) : (
            <p className="text-sm italic text-slate-400">No description provided.</p>
          )}

          <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2 border-y border-slate-100 py-3 text-xs text-slate-600 dark:border-slate-800 dark:text-slate-400">
            <span>
              <strong className="text-slate-800 dark:text-slate-200">Assignee:</strong>{" "}
              {task.assignee ? task.assignee.name : "Unassigned"}
            </span>
            <span>
              <strong className="text-slate-800 dark:text-slate-200">Due:</strong>{" "}
              {task.due_date ? formatDateTime(task.due_date) : "None"}
            </span>
          </div>

          {error && (
            <div className="mt-4">
              <ErrorBanner
                message={error}
                onRetry={activeTab === "comments" ? loadComments : loadActivity}
              />
            </div>
          )}

          {/* Sub-tabs */}
          <div className="mt-4 flex gap-2 border-b border-slate-200 dark:border-slate-800">
            <button
              type="button"
              onClick={() => setActiveTab("comments")}
              className={`min-h-[40px] border-b-2 px-3 py-2 text-sm font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 ${
                activeTab === "comments"
                  ? "border-indigo-600 text-indigo-600 dark:border-indigo-400 dark:text-indigo-400"
                  : "border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              Comments ({comments.length})
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("activity")}
              className={`min-h-[40px] border-b-2 px-3 py-2 text-sm font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 ${
                activeTab === "activity"
                  ? "border-indigo-600 text-indigo-600 dark:border-indigo-400 dark:text-indigo-400"
                  : "border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              Activity ({activities.length})
            </button>
          </div>

          {activeTab === "comments" ? (
            <div className="mt-4 space-y-4">
              {canEdit && (
                <form onSubmit={handleAddComment} className="space-y-2.5">
                  <label htmlFor="new-comment-input" className="sr-only">
                    Add a comment
                  </label>
                  <textarea
                    id="new-comment-input"
                    rows={3}
                    maxLength={2000}
                    value={commentBody}
                    onChange={(e) => setCommentBody(e.target.value)}
                    placeholder="Write a comment..."
                    className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                  />
                  <div className="flex justify-end">
                    <button
                      type="submit"
                      disabled={submittingComment || !commentBody.trim()}
                      className="min-h-[40px] rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 disabled:opacity-50"
                    >
                      {submittingComment ? "Posting..." : "Post comment"}
                    </button>
                  </div>
                </form>
              )}

              {loadingComments ? (
                <p className="text-sm text-slate-500 dark:text-slate-400">Loading comments...</p>
              ) : comments.length === 0 ? (
                <p className="rounded-xl border border-dashed border-slate-200 py-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:text-slate-400">
                  No comments yet.
                </p>
              ) : (
                <ul className="space-y-3">
                  {comments.map((comment) => {
                    const canDeleteComment =
                      isOwner || (canEdit && user && comment.author_id === user.id);
                    return (
                      <li
                        key={comment.id}
                        className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 dark:border-slate-800 dark:bg-slate-800/60"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <span className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                              {comment.author ? comment.author.name : "Deleted user"}
                            </span>
                            <span className="ml-2 text-xs text-slate-500 dark:text-slate-400">
                              {formatDateTime(comment.created_at)}
                            </span>
                          </div>
                          {canDeleteComment && (
                            <button
                              type="button"
                              disabled={deletingCommentId === comment.id}
                              onClick={() => handleDeleteComment(comment.id)}
                              className="rounded-lg px-2 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-600 disabled:opacity-50 dark:text-rose-400 dark:hover:bg-rose-950/60"
                            >
                              {deletingCommentId === comment.id ? "..." : "Delete"}
                            </button>
                          )}
                        </div>
                        <p className="mt-1.5 whitespace-pre-wrap text-sm text-slate-800 break-words dark:text-slate-200">
                          {comment.body}
                        </p>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          ) : (
            <div className="mt-4">
              {loadingActivity ? (
                <p className="text-sm text-slate-500 dark:text-slate-400">Loading activity...</p>
              ) : activities.length === 0 ? (
                <p className="rounded-xl border border-dashed border-slate-200 py-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:text-slate-400">
                  No activity recorded yet.
                </p>
              ) : (
                <ol className="space-y-3">
                  {activities.map((entry) => (
                    <li
                      key={entry.id}
                      className="flex items-start justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/70 px-3.5 py-2.5 text-xs dark:border-slate-800 dark:bg-slate-800/40"
                    >
                      <p className="text-slate-700 dark:text-slate-300">
                        <strong className="font-semibold text-slate-900 dark:text-slate-100">
                          {entry.actor ? entry.actor.name : "System"}
                        </strong>{" "}
                        {describeActivity(entry)}
                      </p>
                      <span className="shrink-0 text-[11px] text-slate-500 dark:text-slate-400">
                        {formatDateTime(entry.created_at)}
                      </span>
                    </li>
                  ))}
                </ol>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
