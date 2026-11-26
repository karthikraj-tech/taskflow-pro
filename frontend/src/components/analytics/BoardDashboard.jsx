import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { extractApiError } from "../../api/client";
import { fetchBoardAnalytics } from "../../api/extrasApi";
import { useTheme } from "../../context/ThemeContext";
import ErrorBanner from "../common/ErrorBanner";

const STATUS_COLORS = ["#6366f1", "#0ea5e9", "#f59e0b", "#10b981"];
const PRIORITY_COLORS = ["#64748b", "#0284c7", "#d97706", "#e11d48"];

export default function BoardDashboard({ boardId, refreshKey, onSelectTask }) {
  const { isDark } = useTheme();
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await fetchBoardAnalytics(boardId);
      setAnalytics(data);
    } catch (err) {
      setError(extractApiError(err, "Could not load dashboard metrics."));
    } finally {
      setLoading(false);
    }
  }, [boardId, refreshKey]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  if (loading) {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[1, 2, 3, 4].map((idx) => (
          <div
            key={idx}
            className="h-28 animate-pulse rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
          />
        ))}
      </div>
    );
  }

  if (error) {
    return <ErrorBanner message={error} onRetry={loadAnalytics} />;
  }

  if (!analytics) return null;

  const statusData = [
    { name: "To Do", count: analytics.by_status.todo || 0 },
    { name: "In Progress", count: analytics.by_status.in_progress || 0 },
    { name: "Review", count: analytics.by_status.review || 0 },
    { name: "Done", count: analytics.by_status.done || 0 },
  ];

  const priorityData = [
    { name: "Low", count: analytics.by_priority.low || 0 },
    { name: "Medium", count: analytics.by_priority.medium || 0 },
    { name: "High", count: analytics.by_priority.high || 0 },
    { name: "Urgent", count: analytics.by_priority.urgent || 0 },
  ];

  const axisColor = isDark ? "#94a3b8" : "#64748b";
  const gridColor = isDark ? "#1e293b" : "#e2e8f0";

  return (
    <section aria-label="Board analytics dashboard" className="space-y-6">
      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
            Total Tasks
          </p>
          <p className="mt-2 text-3xl font-bold text-slate-900 dark:text-slate-100">
            {analytics.total_tasks}
          </p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            {analytics.completed_tasks} completed
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
            Completion
          </p>
          <p className="mt-2 text-3xl font-bold text-indigo-600 dark:text-indigo-400">
            {analytics.completion_percentage}%
          </p>
          <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
            <div
              className="h-full rounded-full bg-indigo-600 transition-all"
              style={{ width: `${Math.min(100, analytics.completion_percentage)}%` }}
            />
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
            Overdue Tasks
          </p>
          <p
            className={`mt-2 text-3xl font-bold ${
              analytics.overdue_count > 0
                ? "text-rose-600 dark:text-rose-400"
                : "text-slate-900 dark:text-slate-100"
            }`}
          >
            {analytics.overdue_count}
          </p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Past due &amp; not done
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
            My Assigned Tasks
          </p>
          <p className="mt-2 text-3xl font-bold text-slate-900 dark:text-slate-100">
            {analytics.my_assigned_count}
          </p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Assigned to you on this board
          </p>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-4 text-sm font-bold text-slate-900 dark:text-slate-100">
            Tasks by Status
          </h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={statusData}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
                <XAxis dataKey="name" tick={{ fill: axisColor, fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fill: axisColor, fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {statusData.map((_, idx) => (
                    <Cell key={idx} fill={STATUS_COLORS[idx % STATUS_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-4 text-sm font-bold text-slate-900 dark:text-slate-100">
            Tasks by Priority
          </h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={priorityData}>
                <CartesianGrid strokeDasharray="3 3" stroke={gridColor} />
                <XAxis dataKey="name" tick={{ fill: axisColor, fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fill: axisColor, fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {priorityData.map((_, idx) => (
                    <Cell key={idx} fill={PRIORITY_COLORS[idx % PRIORITY_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* My Assigned Tasks List */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100">
          My Assigned Tasks ({analytics.my_assigned_count})
        </h2>
        {analytics.my_assigned_tasks.length === 0 ? (
          <p className="mt-3 text-sm text-slate-500 dark:text-slate-400">
            No tasks are currently assigned to you on this board.
          </p>
        ) : (
          <ul className="mt-3 divide-y divide-slate-100 dark:divide-slate-800">
            {analytics.my_assigned_tasks.map((task) => (
              <li
                key={task.id}
                className="flex flex-wrap items-center justify-between gap-2 py-2.5"
              >
                <button
                  type="button"
                  onClick={() => onSelectTask(task)}
                  className="text-left text-sm font-semibold text-indigo-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 dark:text-indigo-400"
                >
                  {task.title}
                </button>
                <div className="flex items-center gap-2 text-xs">
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 capitalize text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                    {task.status.replace("_", " ")}
                  </span>
                  <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 capitalize text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                    {task.priority}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
