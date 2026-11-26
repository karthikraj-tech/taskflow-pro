import { useEffect, useState } from "react";
import {
  addBoardMember,
  removeBoardMember,
  updateBoardMemberRole,
} from "../../api/boardsApi";
import { extractApiError } from "../../api/client";
import { useToast } from "../../context/ToastContext";
import ConfirmModal from "../common/ConfirmModal";

const ROLE_BADGES = {
  owner: "bg-indigo-100 text-indigo-800 border-indigo-200",
  editor: "bg-emerald-100 text-emerald-800 border-emerald-200",
  viewer: "bg-slate-100 text-slate-700 border-slate-200",
};

export default function MembersModal({
  isOpen,
  boardId,
  members,
  isOwner,
  onMembersChanged,
  onClose,
}) {
  const { showToast } = useToast();
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("editor");
  const [error, setError] = useState("");
  const [adding, setAdding] = useState(false);
  const [busyUserId, setBusyUserId] = useState(null);
  const [memberToRemove, setMemberToRemove] = useState(null);

  useEffect(() => {
    if (isOpen) {
      setEmail("");
      setRole("editor");
      setError("");
    }
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen || memberToRemove) return undefined;
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, memberToRemove, onClose]);

  if (!isOpen) return null;

  async function handleAddMember(e) {
    e.preventDefault();
    setError("");
    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      setError("Please enter a user email address.");
      return;
    }

    setAdding(true);
    try {
      const created = await addBoardMember(boardId, { email: trimmedEmail, role });
      onMembersChanged([...members, created]);
      setEmail("");
      showToast(`Added ${created.name} as ${created.role}.`, { type: "success" });
    } catch (err) {
      setError(extractApiError(err, "Could not add member."));
    } finally {
      setAdding(false);
    }
  }

  async function handleRoleChange(userId, newRole) {
    setError("");
    setBusyUserId(userId);
    try {
      const updated = await updateBoardMemberRole(boardId, userId, newRole);
      onMembersChanged(
        members.map((m) => (m.user_id === userId ? updated : m))
      );
      showToast(`Updated ${updated.name}'s role to ${updated.role}.`, { type: "success" });
    } catch (err) {
      setError(extractApiError(err, "Could not update member role."));
    } finally {
      setBusyUserId(null);
    }
  }

  async function confirmRemoveMember() {
    if (!memberToRemove) return;
    setError("");
    setBusyUserId(memberToRemove.user_id);
    try {
      await removeBoardMember(boardId, memberToRemove.user_id);
      onMembersChanged(
        members.filter((m) => m.user_id !== memberToRemove.user_id),
        memberToRemove.user_id
      );
      showToast(`Removed ${memberToRemove.name} from the board.`, { type: "info" });
      setMemberToRemove(null);
    } catch (err) {
      setError(extractApiError(err, "Could not remove member."));
      setMemberToRemove(null);
    } finally {
      setBusyUserId(null);
    }
  }

  return (
    <>
      <div
        className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/50 p-0 sm:p-4"
        role="dialog"
        aria-modal="true"
        aria-labelledby="members-modal-title"
      >
        <div className="flex h-full w-full flex-col bg-white p-5 shadow-xl dark:bg-slate-900 sm:h-auto sm:max-h-[90vh] sm:max-w-lg sm:rounded-2xl sm:border sm:border-slate-200 dark:sm:border-slate-800 sm:p-6">
          <div className="flex items-center justify-between gap-3 border-b border-slate-100 pb-4 dark:border-slate-800">
            <div>
              <h2 id="members-modal-title" className="text-lg font-semibold text-slate-900 dark:text-slate-100">
                Board Members ({members.length})
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {isOwner
                  ? "Invite registered teammates by email and manage roles."
                  : "View who has access to this board."}
              </p>
            </div>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close member management"
              className="flex h-10 w-10 items-center justify-center rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600"
            >
              ✕
            </button>
          </div>

          {error && (
            <div
              role="alert"
              className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700"
            >
              {error}
            </div>
          )}

          {isOwner && (
            <form onSubmit={handleAddMember} className="mt-4 space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-3.5">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                Invite registered user
              </p>
              <div className="flex flex-col gap-2 sm:flex-row">
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="teammate@example.com"
                  aria-label="Member email"
                  className="min-h-[44px] flex-1 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30"
                />
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value)}
                  aria-label="New member role"
                  className="min-h-[44px] rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-800 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/30"
                >
                  <option value="editor">Editor</option>
                  <option value="viewer">Viewer</option>
                  <option value="owner">Owner</option>
                </select>
                <button
                  type="submit"
                  disabled={adding}
                  className="min-h-[44px] rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 focus-visible:ring-offset-2 disabled:opacity-60"
                >
                  {adding ? "Adding..." : "Add"}
                </button>
              </div>
            </form>
          )}

          <ul className="mt-4 flex-1 divide-y divide-slate-100 overflow-y-auto">
            {members.map((member) => (
              <li key={member.user_id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-slate-900">{member.name}</p>
                  <p className="truncate text-xs text-slate-500">{member.email}</p>
                </div>

                {isOwner ? (
                  <div className="flex items-center gap-2">
                    <select
                      aria-label={`Role for ${member.name}`}
                      value={member.role}
                      disabled={busyUserId === member.user_id}
                      onChange={(e) => handleRoleChange(member.user_id, e.target.value)}
                      className="min-h-[40px] rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-800 focus-visible:border-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 disabled:opacity-60"
                    >
                      <option value="owner">Owner</option>
                      <option value="editor">Editor</option>
                      <option value="viewer">Viewer</option>
                    </select>
                    <button
                      type="button"
                      disabled={busyUserId === member.user_id}
                      onClick={() => setMemberToRemove(member)}
                      aria-label={`Remove ${member.name}`}
                      className="min-h-[40px] rounded-lg border border-rose-200 px-2.5 py-1.5 text-xs font-semibold text-rose-700 transition hover:bg-rose-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-600 disabled:opacity-60"
                    >
                      Remove
                    </button>
                  </div>
                ) : (
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize ${
                      ROLE_BADGES[member.role] || ROLE_BADGES.viewer
                    }`}
                  >
                    {member.role}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </div>
      </div>

      <ConfirmModal
        isOpen={Boolean(memberToRemove)}
        title="Remove board member?"
        message={
          memberToRemove
            ? `Remove ${memberToRemove.name} (${memberToRemove.email}) from this board? Any tasks assigned to them will be unassigned.`
            : ""
        }
        confirmLabel="Remove member"
        busy={Boolean(memberToRemove && busyUserId === memberToRemove.user_id)}
        onConfirm={confirmRemoveMember}
        onCancel={() => setMemberToRemove(null)}
      />
    </>
  );
}
