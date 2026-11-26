import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import { fetchBoardTasks } from "../../api/tasksApi";
import EmptyState from "../common/EmptyState";
import ErrorBanner from "../common/ErrorBanner";
import { STATUS_OPTIONS } from "./TaskCard";

export default function TaskListView({
  boardId,
  members,
  canEdit,
  refreshKey,
  onSelectTask,
  onEditTask,
  onDeleteTask,
}) {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [overdue, setOverdue] = useState("");
  const [sortBy, setSortBy] = useState("position");
  const [sortDir, setSortDir] = useState("asc");
  const [page, setPage] = useState(1);
  const [perPage, setPerPage] = useState(10);

  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState({
    page: 1,
    per_page: 10,
    total: 0,
    total_pages: 1,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadList = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = {
        sort_by: sortBy,
        sort_dir: sortDir,
        page,
        per_page: perPage,
      };
      if (q.trim()) params.q = q.trim();
      if (status) params.status = status;
      if (priority) params.priority = priority;
      if (assigneeId) params.assignee_id = assigneeId;
      if (overdue) params.overdue = overdue;

      const res = await fetchBoardTasks(boardId, params);
      setItems(res.items);
      setPagination(res.pagination);
    } catch (err) {
      setError(extractApiError(err, "Could not load task list."));
    } finally {
      setLoading(false);
    }
  }, [boardId, q, status, priority, assigneeId, overdue, sortBy, sortDir, page, perPage, refreshKey]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      loadList();
    }, 180);
    return () => window.clearTimeout(timer);
  }, [loadList]);

  function resetFilters() {
    setQ("");
    setStatus("");
    setPriority("");
    setAssigneeId("");
    setOverdue("");
    setSortBy("position");
    setSortDir("asc");
    setPage(1);
  }

  return (
    <section aria-label="Task list view" className="space-y-4">
      {/* Filter & sort bar */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="lg:col-span-2">
            <label htmlFor="list-search" className="block text-xs font-semibold text-slate-600 dark:text-slate-400">
              Search
            </label>
            <input
              id="list-search"
              type="search"
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setPage(1);
              }}
              placeholder="Search title or description..."
              className="mt-1 min-h-[40px] w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
            />
          </div>

          <div>
            <label htmlFor="list-status" className="block text-xs font-semibold text-slate-600 dark:text-slate-400">
              Status
            </label>
            <select
              id="list-status"
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setPage(1);
              }}
              className="mt-1 min-h-[40px] w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
            >
              <option value="">All statuses</option>
              {STATUS_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="list-priority" className="block text-xs font-semibold text-slate-600 dark:text-slate-400">
              Priority
            </label>
            <select
              id="list-priority"
              value={priority}
              onChange={(e) => {
                setPriority(e.target.value);
                setPage(1);
              }}
              className="mt-1 min-h-[40px] w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
            >
              <option value="">All priorities</option>
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="urgent">Urgent</option>
            </select>
          </div>

          <div>
            <label htmlFor="list-assignee" className="block text-xs font-semibold text-slate-600 dark:text-slate-400">
              Assignee
            </label>
            <select
              id="list-assignee"
              value={assigneeId}
              onChange={(e) => {
                setAssigneeId(e.target.value);
                setPage(1);
              }}
              className="mt-1 min-h-[40px] w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
            >
              <option value="">All assignees</option>
              <option value="unassigned">Unassigned</option>
              {members.map((m) => (
                <option key={m.user_id} value={m.user_id}>
                  {m.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="list-overdue" className="block text-xs font-semibold text-slate-600 dark:text-slate-400">
              Overdue
            </label>
            <select
              id="list-overdue"
              value={overdue}
              onChange={(e) => {
                setOverdue(e.target.value);
                setPage(1);
              }}
              className="mt-1 min-h-[40px] w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
            >
              <option value="">All tasks</option>
              <option value="true">Overdue only</option>
              <option value="false">Not overdue</option>
            </select>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3 dark:border-slate-800">
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="list-sort-by" className="text-xs font-semibold text-slate-600 dark:text-slate-400">
              Sort:
            </label>
            <select
              id="list-sort-by"
              value={sortBy}
              onChange={(e) => {
                setSortBy(e.target.value);
                setPage(1);
              }}
              className="min-h-[36px] rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              <option value="position">Board position</option>
              <option value="due_date">Due date</option>
              <option value="priority">Priority</option>
              <option value="title">Title</option>
              <option value="created_at">Created</option>
              <option value="updated_at">Updated</option>
            </select>
            <select
              aria-label="Sort direction"
              value={sortDir}
              onChange={(e) => {
                setSortDir(e.target.value);
                setPage(1);
              }}
              className="min-h-[36px] rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              <option value="asc">Asc</option>
              <option value="desc">Desc</option>
            </select>
            <select
              aria-label="Items per page"
              value={perPage}
              onChange={(e) => {
                setPerPage(Number(e.target.value));
                setPage(1);
              }}
              className="min-h-[36px] rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              <option value={10}>10 / page</option>
              <option value={20}>20 / page</option>
              <option value={50}>50 / page</option>
            </select>
          </div>

          <button
            type="button"
            onClick={resetFilters}
            className="min-h-[36px] rounded-lg border border-slate-200 px-3 py-1 text-xs font-semibold text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            Reset filters
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={loadList} />}

      {loading ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
          Loading tasks...
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title="No matching tasks"
          description="Try adjusting your search or filter selections."
          actionLabel="Reset filters"
          onAction={resetFilters}
        />
      ) : (
        <>
          {/* Mobile stacked cards (360px+) */}
          <div className="space-y-3 md:hidden">
            {items.map((task) => (
              <article
                key={task.id}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex items-start justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => onSelectTask(task)}
                    className="text-left text-sm font-semibold text-indigo-700 hover:underline dark:text-indigo-400"
                  >
                    {task.title}
                  </button>
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold capitalize text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                    {task.priority}
                  </span>
                </div>
                <div className="mt-2 flex flex-wrap gap-2 text-xs text-slate-500 dark:text-slate-400">
                  <span className="capitalize">{task.status.replace("_", " ")}</span>
                  <span>·</span>
                  <span>{task.assignee ? task.assignee.name : "Unassigned"}</span>
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => onSelectTask(task)}
                    className="min-h-[36px] rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 dark:border-slate-700 dark:text-slate-200"
                  >
                    Details
                  </button>
                  {canEdit && (
                    <>
                      <button
                        type="button"
                        onClick={() => onEditTask(task)}
                        className="min-h-[36px] rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 dark:border-slate-700 dark:text-slate-200"
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        onClick={() => onDeleteTask(task)}
                        className="min-h-[36px] rounded-lg border border-rose-200 px-2.5 py-1 text-xs font-semibold text-rose-700 dark:border-rose-800 dark:text-rose-400"
                      >
                        Delete
                      </button>
                    </>
                  )}
                </div>
              </article>
            ))}
          </div>

          {/* Desktop table */}
          <div className="hidden overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900 md:block">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm dark:divide-slate-800">
              <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-600 dark:bg-slate-800/70 dark:text-slate-300">
                <tr>
                  <th className="px-4 py-3">Task</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Priority</th>
                  <th className="px-4 py-3">Assignee</th>
                  <th className="px-4 py-3">Due date</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {items.map((task) => (
                  <tr key={task.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-3 font-medium text-slate-900 dark:text-slate-100">
                      <button
                        type="button"
                        onClick={() => onSelectTask(task)}
                        className="text-left font-semibold text-indigo-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:text-indigo-400"
                      >
                        {task.title}
                      </button>
                    </td>
                    <td className="px-4 py-3 capitalize text-slate-700 dark:text-slate-300">
                      {task.status.replace("_", " ")}
                    </td>
                    <td className="px-4 py-3 capitalize text-slate-700 dark:text-slate-300">
                      {task.priority}
                    </td>
                    <td className="px-4 py-3 text-slate-600 dark:text-slate-400">
                      {task.assignee ? task.assignee.name : "Unassigned"}
                    </td>
                    <td className="px-4 py-3 text-slate-600 dark:text-slate-400">
                      {task.due_date ? new Date(task.due_date).toLocaleDateString() : "—"}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => onSelectTask(task)}
                          className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                        >
                          Details
                        </button>
                        {canEdit && (
                          <>
                            <button
                              type="button"
                              onClick={() => onEditTask(task)}
                              className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                            >
                              Edit
                            </button>
                            <button
                              type="button"
                              onClick={() => onDeleteTask(task)}
                              className="rounded-lg border border-rose-200 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-50 dark:border-rose-800 dark:text-rose-400 dark:hover:bg-rose-950/60"
                            >
                              Delete
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-xs font-medium text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
            <span>
              Page {pagination.page} of {pagination.total_pages} ({pagination.total} tasks)
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={pagination.page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="min-h-[36px] rounded-lg border border-slate-300 px-3 py-1 font-semibold hover:bg-slate-100 disabled:opacity-40 dark:border-slate-700 dark:hover:bg-slate-800"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={pagination.page >= pagination.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="min-h-[36px] rounded-lg border border-slate-300 px-3 py-1 font-semibold hover:bg-slate-100 disabled:opacity-40 dark:border-slate-700 dark:hover:bg-slate-800"
              >
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
