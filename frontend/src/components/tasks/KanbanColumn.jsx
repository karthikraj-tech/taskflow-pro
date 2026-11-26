import TaskCard from "./TaskCard";

export default function KanbanColumn({
  statusKey,
  title,
  tasks,
  canEdit,
  onAddTask,
  onStatusChange,
  onEditTask,
  onDeleteTask,
}) {
  return (
    <section
      aria-label={`${title} column`}
      className="flex w-[calc(100vw-2.5rem)] shrink-0 snap-center flex-col rounded-2xl border border-slate-200 bg-slate-100/80 p-3.5 sm:w-80 lg:w-auto"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-bold text-slate-800">{title}</h2>
          <span className="rounded-full bg-white px-2 py-0.5 text-xs font-semibold text-slate-600 shadow-sm">
            {tasks.length}
          </span>
        </div>

        {canEdit && (
          <button
            type="button"
            onClick={() => onAddTask(statusKey)}
            className="min-h-[36px] rounded-lg px-2.5 py-1 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600"
          >
            + Add
          </button>
        )}
      </div>

      {tasks.length === 0 ? (
        <div className="flex flex-1 items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white/60 px-3 py-8 text-center text-xs font-medium text-slate-500">
          No tasks in {title}
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          {tasks.map((task) => (
            <TaskCard
              key={task.id}
              task={task}
              canEdit={canEdit}
              onStatusChange={onStatusChange}
              onEdit={onEditTask}
              onDelete={onDeleteTask}
            />
          ))}
        </div>
      )}
    </section>
  );
}
