"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/src/lib/auth/store";
import {
  adminListPrograms,
  adminCreateProgram,
  adminUpdateProgram,
  adminDeleteProgram,
  type AdminProgramOut,
} from "@/src/lib/api/endpoints";
import {
  GraduationCap,
  Plus,
  Trash2,
  BookOpen,
  GitBranch,
  Network,
} from "lucide-react";

type FormState = {
  code: string;
  title: string;
  ects_required: number;
  description: string;
  department_id: string; // keep as string for input
};

export default function AdminProgramsPage() {
  const router = useRouter();
  const me = useAuthStore((s) => s.me);

  const isAdmin = useMemo(() => me?.role === "admin", [me]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [items, setItems] = useState<AdminProgramOut[]>([]);
  const [busyId, setBusyId] = useState<number | null>(null);

  const [form, setForm] = useState<FormState>({
    code: "",
    title: "",
    ects_required: 240,
    description: "",
    department_id: "",
  });

  useEffect(() => {
    if (!me) return;
    if (!isAdmin) {
      router.replace("/dashboard");
      return;
    }

    (async () => {
      try {
        setError(null);
        const res = await adminListPrograms();
        setItems(res);
      } catch (e: unknown) {
        setError(e instanceof Error ? e.message : "Failed to load programs");
      } finally {
        setLoading(false);
      }
    })();
  }, [me, isAdmin, router]);

  async function onCreate() {
    try {
      setError(null);
      const created = await adminCreateProgram({
        code: form.code.trim(),
        title: form.title.trim(),
        ects_required: Number(form.ects_required) || 240,
        description: form.description.trim() || null,
        department_id: form.department_id ? Number(form.department_id) : null,
      });
      setItems((prev) => [created, ...prev].sort((a, b) => a.id - b.id));
      setForm({ code: "", title: "", ects_required: 240, description: "", department_id: "" });
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to create program");
    }
  }

  async function onQuickEdit(programId: number, patch: Partial<AdminProgramOut>) {
    try {
      setBusyId(programId);
      setError(null);
      const updated = await adminUpdateProgram(programId, patch);
      setItems((prev) => prev.map((p) => (p.id === programId ? updated : p)));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to update program");
    } finally {
      setBusyId(null);
    }
  }

  async function onDelete(programId: number) {
    if (!confirm("Delete this program? This will also cascade-delete courses (if FK cascade).")) return;

    try {
      setBusyId(programId);
      setError(null);
      await adminDeleteProgram(programId);
      setItems((prev) => prev.filter((p) => p.id !== programId));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to delete program");
    } finally {
      setBusyId(null);
    }
  }

  if (loading) return <div style={{ padding: 24 }}>Φόρτωση...</div>;

  return (
  <div className="admin-page">
    <section className="admin-hero">
      <div className="admin-hero-icon">
        <GraduationCap size={24} />
      </div>

      <div>
        <h1 className="admin-title">Programs</h1>
        <p className="admin-subtitle">
          Διαχείριση ακαδημαϊκών προγραμμάτων και πρόσβαση στη δομή μαθημάτων.
        </p>
      </div>
    </section>

    {error && (
      <div className="admin-error-banner">
        {error}
      </div>
    )}

    <section className="ui-card">
      <div className="admin-section-head">
        <h2 className="ui-section-title">Create program</h2>
      </div>

      <div className="admin-form-grid">
        <label className="admin-field">
          <span>Code</span>
          <input
            value={form.code}
            onChange={(e) => setForm((p) => ({ ...p, code: e.target.value }))}
            placeholder="CS-BSC"
          />
        </label>

        <label className="admin-field">
          <span>Title</span>
          <input
            value={form.title}
            onChange={(e) => setForm((p) => ({ ...p, title: e.target.value }))}
            placeholder="BSc Computer Science"
          />
        </label>

        <label className="admin-field">
          <span>ECTS required</span>
          <input
            type="number"
            value={form.ects_required}
            onChange={(e) =>
              setForm((p) => ({ ...p, ects_required: Number(e.target.value) }))
            }
          />
        </label>

        <label className="admin-field">
          <span>Department ID</span>
          <input
            value={form.department_id}
            onChange={(e) =>
              setForm((p) => ({ ...p, department_id: e.target.value }))
            }
            placeholder="optional"
          />
        </label>

        <label className="admin-field admin-field-full">
          <span>Description</span>
          <textarea
            value={form.description}
            onChange={(e) =>
              setForm((p) => ({ ...p, description: e.target.value }))
            }
            rows={4}
          />
        </label>
      </div>

      <div className="admin-actions-row">
        <button onClick={onCreate} className="btn btn-primary">
          <Plus size={16} />
          <span>Create program</span>
        </button>
      </div>
    </section>

    <section className="ui-card">
      <div className="admin-section-head">
        <h2 className="ui-section-title">Programs</h2>
        <div className="ui-muted">{items.length} total</div>
      </div>

      <div className="admin-card-list">
        {items.map((p) => (
          <div key={p.id} className="admin-item-card">
            <div className="admin-item-main">
              <div className="admin-item-header">
                <div>
                  <div className="admin-item-title">{p.title}</div>
                  <div className="admin-item-subtitle">
                    {p.code} • ID {p.id}
                  </div>
                </div>

                <div className="admin-item-badge">
                  {p.ects_required} ECTS
                </div>
              </div>

              <div className="admin-inline-form">
                <label className="admin-field">
                  <span>Code</span>
                  <input
                    defaultValue={p.code}
                    disabled={busyId === p.id}
                    onBlur={(e) => {
                      const v = e.target.value.trim();
                      if (v && v !== p.code) onQuickEdit(p.id, { code: v });
                    }}
                  />
                </label>

                <label className="admin-field">
                  <span>Title</span>
                  <input
                    defaultValue={p.title}
                    disabled={busyId === p.id}
                    onBlur={(e) => {
                      const v = e.target.value.trim();
                      if (v && v !== p.title) onQuickEdit(p.id, { title: v });
                    }}
                  />
                </label>

                <label className="admin-field">
                  <span>ECTS</span>
                  <input
                    type="number"
                    defaultValue={p.ects_required}
                    disabled={busyId === p.id}
                    onBlur={(e) => {
                      const v = Number(e.target.value);
                      if (!Number.isNaN(v) && v !== p.ects_required) {
                        onQuickEdit(p.id, { ects_required: v });
                      }
                    }}
                  />
                </label>

                <label className="admin-field">
                  <span>Department ID</span>
                  <input
                    type="number"
                    defaultValue={p.department_id ?? ""}
                    disabled={busyId === p.id}
                    onBlur={(e) => {
                      const raw = e.target.value;
                      const v = raw === "" ? null : Number(raw);
                      if (v !== p.department_id) {
                        onQuickEdit(p.id, { department_id: v });
                      }
                    }}
                  />
                </label>
              </div>
            </div>

            <div className="admin-item-actions">
              <Link href={`/admin/programs/${p.id}/courses`} className="btn btn-secondary admin-link-btn">
                <BookOpen size={16} />
                <span>Courses</span>
              </Link>

              <Link href={`/admin/programs/${p.id}/prerequisites`} className="btn btn-secondary admin-link-btn">
                <GitBranch size={16} />
                <span>Prereqs</span>
              </Link>

              <Link href={`/admin/programs/${p.id}/graph`} className="btn btn-secondary admin-link-btn">
                <Network size={16} />
                <span>Graph</span>
              </Link>

              <button
                onClick={() => onDelete(p.id)}
                disabled={busyId === p.id}
                className="btn btn-secondary"
              >
                <Trash2 size={16} />
                <span>Delete</span>
              </button>
            </div>
          </div>
        ))}

        {items.length === 0 && (
          <div className="admin-empty-state">No programs yet.</div>
        )}
      </div>
    </section>
  </div>
);
}