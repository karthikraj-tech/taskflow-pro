import { useDroppable } from "@dnd-kit/core";
import { SortableContext, verticalListSortingStrategy } from "@dnd-kit/sortable";
import TaskCard from "./TaskCard";

export default function KanbanColumn({
  statusKey,
  title,
  tasks,
  canEdit,
  onAddTask,
  onStatusChange,
  onOpenDetails,
  onEditTask,
  onDeleteTask,
}) {
  const { setNodeRef, isOver } = useDroppable({
    id: `col:${statusKey}`,
    data: { type: "column", status: statusKey },
    disabled: !canEdit,
  });

  return (
    <section
      ref={setNodeRef}
      aria-label={`${title} column`}
      className={`flex w-[calc(100vw-2.5rem)] shrink-0 snap-center flex-col rounded-2xl border p-3.5 transition sm:w-80 lg:w-auto ${
        isOver && canEdit
          ? "border-indigo-400 bg-indigo-50/70 ring-2 ring-indigo-400/40 dark:bg-indigo-950/40"
          : "border-slate-200 bg-slate-100/80 dark:border-slate-800 dark:bg-slate-900/60"
      }`}
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-bold text-slate-800 dark:text-slate-100">{title}</h2>
          <span className="rounded-full bg-white px-2 py-0.5 text-xs font-semibold text-slate-600 shadow-sm dark:bg-slate-800 dark:text-slate-300">
            {tasks.length}
          </span>
        </div>

        {canEdit && (
          <button
            type="button"
            onClick={() => onAddTask(statusKey)}
            className="min-h-[36px] rounded-lg px-2.5 py-1 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:text-indigo-400 dark:hover:bg-indigo-950/50"
          >
            + Add
          </button>
        )}
      </div>

      <SortableContext items={tasks.map((t) => t.id)} strategy={verticalListSortingStrategy}>
        {tasks.length === 0 ? (
          <div className="flex min-h-[120px] flex-1 items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white/60 px-3 py-8 text-center text-xs font-medium text-slate-500 dark:border-slate-700 dark:bg-slate-900/50 dark:text-slate-400">
            {canEdit ? `Drop or add tasks in ${title}` : `No tasks in ${title}`}
          </div>
        ) : (
          <div className="flex flex-1 flex-col gap-3">
            {tasks.map((task) => (
              <TaskCard
                key={task.id}
                task={task}
                canEdit={canEdit}
                onStatusChange={onStatusChange}
                onOpenDetails={onOpenDetails}
                onEdit={onEditTask}
                onDelete={onDeleteTask}
              />
            ))}
          </div>
        )}
      </SortableContext>
    </section>
  );
}
