"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import { useAuthStore } from "@/src/lib/auth/store";
import { getErrorMessage } from "@/src/lib/utils/errors";
import {
  adminListUsers,
  adminRevokeSessions,
  adminSetUserProgram,
  adminSetUserRole,
  adminListPrograms,
  type AdminUserOut,
  type AdminProgramOut,
} from "@/src/lib/api/endpoints";
import {
  Users,
  Shield,
  GraduationCap,
  KeyRound,
  RefreshCcw,
  UserCog,
} from "lucide-react";

export default function AdminUsersPage() {
  const router = useRouter();
  const me = useAuthStore((s) => s.me);

  const [loading, setLoading] = useState(true);
  const [users, setUsers] = useState<AdminUserOut[]>([]);
  const [programs, setPrograms] = useState<AdminProgramOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [programDrafts, setProgramDrafts] = useState<Record<number, string>>({});

  const isAdmin = useMemo(() => me?.role === "admin", [me]);

  useEffect(() => {
    async function init() {
      if (!me) return;

      if (!isAdmin) {
        router.replace("/dashboard");
        return;
      }

      try {
        const [usersRes, programsRes] = await Promise.all([
          adminListUsers(),
          adminListPrograms(),
        ]);

        setUsers(usersRes);
        setPrograms(programsRes);

        const drafts: Record<number, string> = {};
        for (const u of usersRes) {
          drafts[u.id] =
            "program_id" in u && typeof u.program_id === "number"
              ? String(u.program_id)
              : "";
        }
        setProgramDrafts(drafts);
      } catch (e: unknown) {
        setError(getErrorMessage(e) ?? "Failed to load users");
      } finally {
        setLoading(false);
      }
    }

    init();
  }, [me, isAdmin, router]);

  async function changeRole(userId: number, role: "student" | "admin") {
    setBusyId(userId);
    setError(null);

    try {
      const updated = await adminSetUserRole(userId, role);
      setUsers((prev) => prev.map((u) => (u.id === userId ? updated : u)));
    } catch (e: unknown) {
      setError(getErrorMessage(e) ?? "Failed to set role");
    } finally {
      setBusyId(null);
    }
  }

  async function setProgram(userId: number) {
    setBusyId(userId);
    setError(null);

    try {
      const raw = programDrafts[userId] ?? "";
      const parsed = raw === "" ? null : Number(raw);

      if (raw !== "" && (!Number.isInteger(parsed) || Number(parsed) <= 0)) {
        throw new Error("Program must be selected or empty");
      }

      const updated = await adminSetUserProgram(userId, parsed);

      setUsers((prev) => prev.map((u) => (u.id === userId ? updated : u)));
      setProgramDrafts((prev) => ({
        ...prev,
        [userId]: parsed === null ? "" : String(parsed),
      }));
    } catch (e: unknown) {
      setError(getErrorMessage(e) ?? "Failed to set program");
    } finally {
      setBusyId(null);
    }
  }

  async function clearProgram(userId: number) {
    setBusyId(userId);
    setError(null);

    try {
      const updated = await adminSetUserProgram(userId, null);
      setUsers((prev) => prev.map((u) => (u.id === userId ? updated : u)));
      setProgramDrafts((prev) => ({
        ...prev,
        [userId]: "",
      }));
    } catch (e: unknown) {
      setError(getErrorMessage(e) ?? "Failed to clear program");
    } finally {
      setBusyId(null);
    }
  }

  async function revoke(userId: number) {
    setBusyId(userId);
    setError(null);

    try {
      const res = await adminRevokeSessions(userId);
      alert(`Revoked refresh tokens: ${res.revoked_refresh_tokens}`);
    } catch (e: unknown) {
      setError(getErrorMessage(e) ?? "Failed to revoke sessions");
    } finally {
      setBusyId(null);
    }
  }

  function getProgramLabel(programId: number | null) {
    if (programId == null) return "No program";
    const p = programs.find((x) => x.id === programId);
    if (!p) return `Program #${programId}`;
    return `${p.title} (${p.code})`;
  }

  if (!me) return null;
  if (!isAdmin) return null;
  if (loading) return <div style={{ padding: 24 }}>Φόρτωση χρηστών...</div>;

  return (
    <div className="admin-page">
      <section className="admin-hero">
        <div className="admin-hero-icon">
          <Users size={24} />
        </div>

        <div>
          <h1 className="admin-title">Users</h1>
          <p className="admin-subtitle">
            Διαχείριση ρόλων, ανάθεσης προγράμματος και ενεργών sessions.
          </p>
        </div>
      </section>

      {error && <div className="admin-error-banner">{error}</div>}

      <section className="ui-card">
        <div className="admin-section-head">
          <h2 className="ui-section-title">Users list</h2>
          <div className="ui-muted">{users.length} users</div>
        </div>

        <div className="admin-card-list">
          {users.map((u) => {
            const currentProgramId =
              "program_id" in u && typeof u.program_id === "number"
                ? u.program_id
                : null;

            return (
              <div key={u.id} className="admin-item-card">
                <div className="admin-item-main">
                  <div className="admin-item-header">
                    <div>
                      <div className="admin-item-title">{u.email}</div>
                      <div className="admin-item-subtitle">User ID {u.id}</div>
                    </div>

                    <div className="admin-user-badges">
                      <span className="ui-badge">
                        <Shield size={14} />
                        {u.role}
                      </span>

                      <span className="ui-badge">
                        <GraduationCap size={14} />
                        {getProgramLabel(currentProgramId)}
                      </span>
                    </div>
                  </div>

                  <div className="admin-inline-form">
                    <label className="admin-field">
                      <span>Program</span>
                      <select
                        value={programDrafts[u.id] ?? ""}
                        disabled={busyId === u.id}
                        onChange={(e) =>
                          setProgramDrafts((prev) => ({
                            ...prev,
                            [u.id]: e.target.value,
                          }))
                        }
                      >
                        <option value="">No program</option>
                        {programs.map((program) => (
                          <option key={program.id} value={program.id}>
                            {program.title} ({program.code})
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                </div>

                <div className="admin-item-actions">
                  <button
                    onClick={() => router.push(`/admin/users/${u.id}`)}
                    className="btn btn-secondary"
                  >
                    <UserCog size={16} />
                    <span>Manage grades</span>
                  </button>

                  <button
                    disabled={busyId === u.id || u.role === "admin"}
                    onClick={() => changeRole(u.id, "admin")}
                    className="btn btn-secondary"
                  >
                    <Shield size={16} />
                    <span>Make admin</span>
                  </button>

                  <button
                    disabled={busyId === u.id || u.role === "student"}
                    onClick={() => changeRole(u.id, "student")}
                    className="btn btn-secondary"
                  >
                    <Users size={16} />
                    <span>Make student</span>
                  </button>

                  <button
                    disabled={busyId === u.id}
                    onClick={() => setProgram(u.id)}
                    className="btn btn-secondary"
                  >
                    <GraduationCap size={16} />
                    <span>Set program</span>
                  </button>

                  <button
                    disabled={busyId === u.id || currentProgramId === null}
                    onClick={() => clearProgram(u.id)}
                    className="btn btn-secondary"
                  >
                    <RefreshCcw size={16} />
                    <span>Clear program</span>
                  </button>

                  <button
                    disabled={busyId === u.id}
                    onClick={() => revoke(u.id)}
                    className="btn btn-secondary"
                  >
                    <KeyRound size={16} />
                    <span>Revoke sessions</span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}