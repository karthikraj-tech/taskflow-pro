import { useEffect, useState } from "react";
import { Route, Routes } from "react-router-dom";
import apiClient from "./api/client";

function FoundationStatusPage() {
  const [status, setStatus] = useState("checking");
  const [message, setMessage] = useState("Checking backend health...");

  useEffect(() => {
    let active = true;

    apiClient
      .get("/health")
      .then((res) => {
        if (!active) return;
        setStatus("ok");
        setMessage(`API status: ${res.data.status}`);
      })
      .catch(() => {
        if (!active) return;
        setStatus("offline");
        setMessage("Backend not running yet (start Flask on port 5000 to verify).");
      });

    return () => {
      active = false;
    };
  }, []);

  const badgeStyle =
    status === "ok"
      ? "bg-emerald-100 text-emerald-800 border-emerald-200"
      : status === "checking"
        ? "bg-amber-100 text-amber-800 border-amber-200"
        : "bg-slate-100 text-slate-700 border-slate-200";

  return (
    <main className="min-h-screen flex items-center justify-center p-4">
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between gap-3">
          <h1 className="text-xl font-bold tracking-tight text-slate-900">
            TaskFlow Pro
          </h1>
          <span className="rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700">
            Phase 1
          </span>
        </div>

        <p className="mt-2 text-sm text-slate-600">
          Foundation ready: React, Vite, Tailwind CSS, React Router, and Axios are wired up.
        </p>

        <div className={`mt-5 rounded-xl border px-3.5 py-2.5 text-sm font-medium ${badgeStyle}`}>
          {message}
        </div>
      </section>
    </main>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="*" element={<FoundationStatusPage />} />
    </Routes>
  );
}
