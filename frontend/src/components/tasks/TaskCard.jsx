import { useState } from "react";

export const STATUS_OPTIONS = [
  { value: "todo", label: "To Do" },
  { value: "in_progress", label: "In Progress" },
  { value: "review", label: "Review" },
  { value: "done", label: "Done" },
];

const PRIORITY_STYLES = {
  low: "bg-slate-100 text-slate-700 border-slate-200",
  medium: "bg-sky-100 text-sky-800 border-sky-200",
  high: "bg-amber-100 text-amber-800 border-amber-200",
  urgent: "bg-rose-100 text-rose-800 border-rose-200",
};

function formatDueDate(isoString) {
  if (!isoString) return null;
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
  });
}

function isTaskOverdue(task) {
  if (!task.due_date || task.status === "done") return false;
  return new Date(task.due_date).getTime() < Date.now();
}

export default function TaskCard({
  task,
  canEdit,
  onStatusChange,
  onEdit,
  onDelete,
}) {
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const overdue = isTaskOverdue(task);
  const formattedDue = formatDueDate(task.due_date);

  async function handleSelectChange(e) {
    const newStatus = e.target.value;
    if (newStatus === task.status) return;
    setUpdatingStatus(true);
    try {
      await onStatusChange(task, newStatus);
    } finally {
      setUpdatingStatus(false);
    }
  }

  return (
    <article className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm transition hover:border-slate-300">
      <div className="flex items-start justify-between gap-2">
        <h3 className="text-sm font-semibold leading-snug text-slate-900 break-words">
          {task.title}
        </h3>
        <span
          className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-semibold capitalize ${
            PRIORITY_STYLES[task.priority] || PRIORITY_STYLES.medium
          }`}
        >
          {task.priority}
        </span>
      </div>

      {task.description && (
        <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-slate-600 break-words">
          {task.description}
        </p>
      )}

      {task.tags && task.tags.length > 0 && (
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {task.tags.map((tag) => (
            <span
              key={tag}
              className="rounded-md bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700"
            >
              #{tag}
            </span>
          ))}
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
        <span className="truncate max-w-[140px]">
          {task.assignee ? `Assigned: ${task.assignee.name}` : "Unassigned"}
        </span>
        {formattedDue && (
          <span
            className={`rounded-md px-1.5 py-0.5 font-medium ${
              overdue ? "bg-rose-100 text-rose-800" : "bg-slate-100 text-slate-700"
            }`}
          >
            {overdue ? `Overdue · ${formattedDue}` : `Due ${formattedDue}`}
          </span>
        )}
      </div>

      {canEdit && (
        <div className="mt-3.5 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
          <label className="sr-only" htmlFor={`status-${task.id}`}>
            Change status for {task.title}
          </label>
          <select
            id={`status-${task.id}`}
            aria-label={`Change status for ${task.title}`}
            value={task.status}
            disabled={updatingStatus}
            onChange={handleSelectChange}
            className="min-h-[40px] flex-1 rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-800 focus-visible:border-indigo-500 focus-visible:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 disabled:opacity-60"
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={() => onEdit(task)}
            className="min-h-[40px] rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600"
          >
            Edit
          </button>

          <button
            type="button"
            onClick={() => onDelete(task)}
            aria-label={`Delete ${task.title}`}
            className="min-h-[40px] rounded-lg border border-rose-200 px-2.5 py-1.5 text-xs font-semibold text-rose-700 transition hover:bg-rose-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-600"
          >
            Delete
          </button>
        </div>
      )}
    </article>
  );
}
