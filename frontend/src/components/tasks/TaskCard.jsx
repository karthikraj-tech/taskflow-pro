import { useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { useState } from "react";

export const STATUS_OPTIONS = [
  { value: "todo", label: "To Do" },
  { value: "in_progress", label: "In Progress" },
  { value: "review", label: "Review" },
  { value: "done", label: "Done" },
];

const PRIORITY_STYLES = {
  low: "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
  medium: "bg-sky-100 text-sky-800 border-sky-200 dark:bg-sky-950 dark:text-sky-300 dark:border-sky-800",
  high: "bg-amber-100 text-amber-800 border-amber-200 dark:bg-amber-950 dark:text-amber-300 dark:border-amber-800",
  urgent: "bg-rose-100 text-rose-800 border-rose-200 dark:bg-rose-950 dark:text-rose-300 dark:border-rose-800",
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
  isDragOverlay = false,
  onStatusChange,
  onOpenDetails,
  onEdit,
  onDelete,
}) {
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const {
    attributes,
    listeners,
    setNodeRef,
    setActivatorNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({
    id: task.id,
    data: { type: "task", task },
    disabled: !canEdit || isDragOverlay,
  });

  const style = isDragOverlay
    ? undefined
    : {
        transform: CSS.Transform.toString(transform),
        transition,
      };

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
    <article
      ref={isDragOverlay ? undefined : setNodeRef}
      style={style}
      className={`rounded-xl border bg-white p-3.5 shadow-sm transition dark:bg-slate-900 ${
        isDragging
          ? "border-indigo-400 opacity-40 ring-2 ring-indigo-500/30"
          : isDragOverlay
            ? "border-indigo-500 shadow-xl ring-2 ring-indigo-500/40"
            : "border-slate-200 hover:border-slate-300 dark:border-slate-800 dark:hover:border-slate-700"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-start gap-1.5">
          {canEdit && !isDragOverlay && (
            <button
              ref={setActivatorNodeRef}
              type="button"
              aria-label={`Drag ${task.title}`}
              title="Drag to reorder or move"
              {...attributes}
              {...listeners}
              className="mt-0.5 flex h-7 w-6 shrink-0 cursor-grab touch-none items-center justify-center rounded-md text-slate-400 transition hover:bg-slate-100 hover:text-slate-600 active:cursor-grabbing focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:hover:bg-slate-800 dark:hover:text-slate-200"
            >
              <svg className="h-4 w-4" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
                <circle cx="5.5" cy="3.5" r="1.2" />
                <circle cx="10.5" cy="3.5" r="1.2" />
                <circle cx="5.5" cy="8" r="1.2" />
                <circle cx="10.5" cy="8" r="1.2" />
                <circle cx="5.5" cy="12.5" r="1.2" />
                <circle cx="10.5" cy="12.5" r="1.2" />
              </svg>
            </button>
          )}
          {onOpenDetails && !isDragOverlay ? (
            <button
              type="button"
              onClick={() => onOpenDetails(task)}
              className="text-left text-sm font-semibold leading-snug text-slate-900 hover:text-indigo-600 break-words focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:text-slate-100 dark:hover:text-indigo-400"
            >
              {task.title}
            </button>
          ) : (
            <h3 className="text-sm font-semibold leading-snug text-slate-900 break-words dark:text-slate-100">
              {task.title}
            </h3>
          )}
        </div>

        <span
          className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-semibold capitalize ${
            PRIORITY_STYLES[task.priority] || PRIORITY_STYLES.medium
          }`}
        >
          {task.priority}
        </span>
      </div>

      {task.description && (
        <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-slate-600 break-words dark:text-slate-400">
          {task.description}
        </p>
      )}

      {task.tags && task.tags.length > 0 && (
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {task.tags.map((tag) => (
            <span
              key={tag}
              className="rounded-md bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
            >
              #{tag}
            </span>
          ))}
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
        <span className="max-w-[140px] truncate">
          {task.assignee ? `Assigned: ${task.assignee.name}` : "Unassigned"}
        </span>
        {formattedDue && (
          <span
            className={`rounded-md px-1.5 py-0.5 font-medium ${
              overdue
                ? "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300"
                : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
            }`}
          >
            {overdue ? `Overdue · ${formattedDue}` : `Due ${formattedDue}`}
          </span>
        )}
      </div>

      {!isDragOverlay && (
        <div className="mt-3.5 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
          {canEdit ? (
            <>
              <label className="sr-only" htmlFor={`status-${task.id}`}>
                Change status for {task.title}
              </label>
              <select
                id={`status-${task.id}`}
                aria-label={`Change status for ${task.title}`}
                value={task.status}
                disabled={updatingStatus}
                onChange={handleSelectChange}
                className="min-h-[40px] flex-1 rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-800 focus-visible:border-indigo-500 focus-visible:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:focus-visible:bg-slate-800"
              >
                {STATUS_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>

              {onOpenDetails && (
                <button
                  type="button"
                  onClick={() => onOpenDetails(task)}
                  className="min-h-[40px] rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  Notes
                </button>
              )}

              <button
                type="button"
                onClick={() => onEdit(task)}
                className="min-h-[40px] rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                Edit
              </button>

              <button
                type="button"
                onClick={() => onDelete(task)}
                aria-label={`Delete ${task.title}`}
                className="min-h-[40px] rounded-lg border border-rose-200 px-2.5 py-1.5 text-xs font-semibold text-rose-700 transition hover:bg-rose-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-600 dark:border-rose-800 dark:text-rose-400 dark:hover:bg-rose-950/60"
              >
                Delete
              </button>
            </>
          ) : (
            onOpenDetails && (
              <button
                type="button"
                onClick={() => onOpenDetails(task)}
                className="min-h-[38px] w-full rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                View comments &amp; activity
              </button>
            )
          )}
        </div>
      )}
    </article>
  );
}
