import { useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import { createTask, updateTask } from "../../api/tasksApi";
import { useToast } from "../../context/ToastContext";
import { STATUS_OPTIONS } from "./TaskCard";

function toLocalInputValue(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`;
}

function fromLocalInputValue(localValue) {
  if (!localValue) return null;
  const parsed = new Date(localValue);
  if (Number.isNaN(parsed.getTime())) return null;
  return parsed.toISOString();
}

export default function TaskFormPanel({
  isOpen,
  boardId,
  task,
  defaultStatus = "todo",
  members,
  onSaved,
  onConflictLatest,
  onClose,
}) {
  const { showToast } = useToast();
  const isEditing = Boolean(task);

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState(defaultStatus);
  const [priority, setPriority] = useState("medium");
  const [dueDate, setDueDate] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [tagsText, setTagsText] = useState("");
  const [version, setVersion] = useState(1);
  const [conflictNotice, setConflictNotice] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function populateFromTask(sourceTask) {
    setTitle(sourceTask.title || "");
    setDescription(sourceTask.description || "");
    setStatus(sourceTask.status || "todo");
    setPriority(sourceTask.priority || "medium");
    setDueDate(toLocalInputValue(sourceTask.due_date));
    setAssigneeId(sourceTask.assignee_id ? String(sourceTask.assignee_id) : "");
    setTagsText((sourceTask.tags || []).join(", "));
    setVersion(sourceTask.version || 1);
  }

  useEffect(() => {
    if (!isOpen) return;
    setError("");
    setConflictNotice("");
    if (task) {
      populateFromTask(task);
    } else {
      setTitle("");
      setDescription("");
      setStatus(defaultStatus || "todo");
      setPriority("medium");
      setDueDate("");
      setAssigneeId("");
      setTagsText("");
      setVersion(1);
    }
  }, [isOpen, task, defaultStatus]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const onKeyDown = (e) => {
      if (e.key === "Escape" && !submitting) onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, submitting, onClose]);

  if (!isOpen) return null;

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setConflictNotice("");

    const trimmedTitle = title.trim();
    if (!trimmedTitle) {
      setError("Task title is required.");
      return;
    }

    const parsedTags = tagsText
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);

    const payload = {
      title: trimmedTitle,
      description,
      status,
      priority,
      due_date: fromLocalInputValue(dueDate),
      assignee_id: assigneeId ? Number(assigneeId) : null,
      tags: parsedTags,
    };

    setSubmitting(true);
    try {
      if (isEditing) {
        const updated = await updateTask(boardId, task.id, {
          ...payload,
          version,
        });
        onSaved(updated, "update");
        showToast("Task updated.", { type: "success" });
        onClose();
      } else {
        const created = await createTask(boardId, payload);
        onSaved(created, "create");
        showToast("Task created.", { type: "success" });
        onClose();
      }
    } catch (err) {
      if (err.response?.status === 409 && err.response?.data?.task) {
        const latestTask = err.response.data.task;
        populateFromTask(latestTask);
        onConflictLatest(latestTask);
        const msg =
          "Someone else changed this task while you were editing. The latest version has been loaded—review and save again if needed.";
        setConflictNotice(msg);
        showToast("Someone else updated this task. Loaded the latest version.", {
          type: "warning",
          duration: 5500,
        });
      } else {
        setError(extractApiError(err, "Unable to save task."));
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/50"
      role="dialog"
      aria-modal="true"
      aria-labelledby="task-panel-title"
    >
      {/* Full screen on 360px mobile, right slide-over panel on sm+ */}
      <div className="flex h-full w-full flex-col bg-white shadow-2xl dark:bg-slate-900 sm:max-w-lg">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div>
            <h2 id="task-panel-title" className="text-lg font-semibold text-slate-900 dark:text-slate-100">
              {isEditing ? "Edit task" : "New task"}
            </h2>
            {isEditing && (
              <p className="text-xs text-slate-500 dark:text-slate-400">Version {version}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            aria-label="Close task panel"
            className="flex h-11 w-11 items-center justify-center rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600"
          >
            ✕
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-1 flex-col overflow-y-auto px-5 py-5">
          {conflictNotice && (
            <div
              role="alert"
              className="mb-4 rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-3 text-sm font-medium text-amber-900"
            >
              {conflictNotice}
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700"
            >
              {error}
            </div>
          )}

          <div className="space-y-4">
            <div>
              <label htmlFor="task-title" className="block text-sm font-medium text-slate-700">
                Title
              </label>
              <input
                id="task-title"
                type="text"
                required
                maxLength={200}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="What needs to get done?"
                className="mt-1 min-h-[44px] w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30"
              />
            </div>

            <div>
              <label htmlFor="task-desc" className="block text-sm font-medium text-slate-700">
                Description
              </label>
              <textarea
                id="task-desc"
                rows={4}
                maxLength={5000}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Add helpful context or acceptance criteria..."
                className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30"
              />
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="task-status" className="block text-sm font-medium text-slate-700">
                  Status
                </label>
                <select
                  id="task-status"
                  value={status}
                  onChange={(e) => setStatus(e.target.value)}
                  className="mt-1 min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30"
                >
                  {STATUS_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="task-priority" className="block text-sm font-medium text-slate-700">
                  Priority
                </label>
                <select
                  id="task-priority"
                  value={priority}
                  onChange={(e) => setPriority(e.target.value)}
                  className="mt-1 min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30"
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                  <option value="urgent">Urgent</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="task-assignee" className="block text-sm font-medium text-slate-700">
                  Assignee
                </label>
                <select
                  id="task-assignee"
                  value={assigneeId}
                  onChange={(e) => setAssigneeId(e.target.value)}
                  className="mt-1 min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30"
                >
                  <option value="">Unassigned</option>
                  {members.map((m) => (
                    <option key={m.user_id} value={m.user_id}>
                      {m.name} ({m.role})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="task-due" className="block text-sm font-medium text-slate-700">
                  Due date
                </label>
                <input
                  id="task-due"
                  type="datetime-local"
                  value={dueDate}
                  onChange={(e) => setDueDate(e.target.value)}
                  className="mt-1 min-h-[44px] w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30"
                />
              </div>
            </div>

            <div>
              <label htmlFor="task-tags" className="block text-sm font-medium text-slate-700">
                Tags
              </label>
              <input
                id="task-tags"
                type="text"
                value={tagsText}
                onChange={(e) => setTagsText(e.target.value)}
                placeholder="frontend, bug, sprint-2"
                className="mt-1 min-h-[44px] w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30"
              />
              <p className="mt-1 text-xs text-slate-500">Separate tags with commas (up to 10).</p>
            </div>
          </div>

          <div className="mt-auto flex flex-col-reverse gap-2.5 border-t border-slate-200 pt-5 sm:flex-row sm:justify-end">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="min-h-[44px] rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="min-h-[44px] rounded-xl bg-indigo-600 px-5 py-2 text-sm font-semibold text-white transition hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 focus-visible:ring-offset-2 disabled:opacity-60"
            >
              {submitting ? "Saving..." : isEditing ? "Save changes" : "Create task"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
