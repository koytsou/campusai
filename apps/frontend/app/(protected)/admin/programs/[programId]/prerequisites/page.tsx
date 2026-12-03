"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";

import { useAuthStore } from "@/src/lib/auth/store";
import {
  adminListCourses,
  adminListProgramPrereqs,
  adminAddPrereq,
  adminDeletePrereq,
  type AdminCourseOut,
  type AdminPrereqPairOut,
  type AdminPrereqOut,
} from "@/src/lib/api/endpoints";
import { getErrorMessage } from "@/src/lib/utils/errors";
import {
  GitBranch,
  ArrowLeft,
  Plus,
  Trash2,
  ArrowRight,
} from "lucide-react";

export default function AdminProgramPrereqsPage() {
  const router = useRouter();
  const params = useParams<{ programId: string }>();
  const programId = Number(params.programId);

  const me = useAuthStore((s) => s.me);
  const isAdmin = useMemo(() => me?.role === "admin", [me]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [courses, setCourses] = useState<AdminCourseOut[]>([]);
  const [pairs, setPairs] = useState<AdminPrereqPairOut[]>([]);

  const [courseId, setCourseId] = useState<number | "">("");
  const [prereqCourseId, setPrereqCourseId] = useState<number | "">("");

  const [busy, setBusy] = useState(false);

  function buildPairFromIds(created: AdminPrereqOut): AdminPrereqPairOut | null {
    const course = courses.find((c) => c.id === created.course_id);
    const prerequisite = courses.find((c) => c.id === created.prereq_course_id);

    if (!course || !prerequisite) return null;

    return {
      id: created.id,
      course: {
        id: course.id,
        code: course.code,
        title: course.title,
        ects: course.ects,
      },
      prerequisite: {
        id: prerequisite.id,
        code: prerequisite.code,
        title: prerequisite.title,
        ects: prerequisite.ects,
      },
    };
  }

  useEffect(() => {
    if (!me) return;
    if (!isAdmin) {
      router.replace("/dashboard");
      return;
    }

    (async () => {
      setError(null);
      setLoading(true);

      try {
        const [cs, pr] = await Promise.all([
          adminListCourses(programId),
          adminListProgramPrereqs(programId),
        ]);

        setCourses(cs);
        setPairs(pr);

        if (cs.length > 0) {
          setCourseId(cs[0].id);
          setPrereqCourseId(cs.length > 1 ? cs[1].id : cs[0].id);
        }
      } catch (e: unknown) {
        setError(getErrorMessage(e) ?? "Failed to load prerequisites");
      } finally {
        setLoading(false);
      }
    })();
  }, [me, isAdmin, router, programId]);

  if (!me) return null;
  if (!isAdmin) return null;
  if (loading) return <div style={{ padding: 24 }}>Φόρτωση...</div>;

  async function onAdd() {
    if (courseId === "" || prereqCourseId === "") return;

    setError(null);
    setBusy(true);

    try {
      const created = await adminAddPrereq({
        course_id: courseId,
        prereq_course_id: prereqCourseId,
      });

      const newPair = buildPairFromIds(created);

      setPairs((prev) => {
        const exists = prev.some(
          (x) =>
            x.course.id === created.course_id &&
            x.prerequisite.id === created.prereq_course_id
        );

        const next = exists ? prev : newPair ? [...prev, newPair] : prev;

        next.sort(
          (a, b) =>
            a.course.id - b.course.id || a.prerequisite.id - b.prerequisite.id
        );

        return next;
      });
    } catch (e: unknown) {
      setError(getErrorMessage(e) ?? "Failed to add prerequisite");
    } finally {
      setBusy(false);
    }
  }

  async function onDelete(p: { course_id: number; prereq_course_id: number }) {
    if (!confirm("Να διαγραφεί αυτό το prerequisite pair;")) return;

    setError(null);
    setBusy(true);

    try {
      await adminDeletePrereq(p.course_id, p.prereq_course_id);
      setPairs((prev) =>
        prev.filter(
          (x) =>
            !(
              x.course.id === p.course_id &&
              x.prerequisite.id === p.prereq_course_id
            )
        )
      );
    } catch (e: unknown) {
      setError(getErrorMessage(e) ?? "Failed to delete prerequisite");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="admin-page">
      <section className="admin-hero">
        <div className="admin-hero-icon">
          <GitBranch size={24} />
        </div>

        <div>
          <h1 className="admin-title">Prerequisites</h1>
          <p className="admin-subtitle">
            Διαχείριση σχέσεων προαπαιτούμενων για το πρόγραμμα #{programId}.
          </p>
        </div>
      </section>

      <div className="admin-actions-row">
        <Link
          href={`/admin/programs/${programId}/courses`}
          className="btn btn-secondary admin-link-btn"
        >
          <ArrowLeft size={16} />
          <span>Back to Courses</span>
        </Link>
      </div>

      {error && <div className="admin-error-banner">{error}</div>}

      <section className="ui-card">
        <div className="admin-section-head">
          <h2 className="ui-section-title">Add prerequisite</h2>
        </div>

        <div className="admin-form-grid">
          <label className="admin-field">
            <span>Course</span>
            <select
              value={courseId}
              onChange={(e) => setCourseId(Number(e.target.value))}
            >
              {courses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.code} — {c.title}
                </option>
              ))}
            </select>
          </label>

          <label className="admin-field">
            <span>Prerequisite course</span>
            <select
              value={prereqCourseId}
              onChange={(e) => setPrereqCourseId(Number(e.target.value))}
            >
              {courses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.code} — {c.title}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="admin-actions-row">
          <button
            onClick={onAdd}
            disabled={
              busy ||
              courseId === "" ||
              prereqCourseId === "" ||
              courseId === prereqCourseId
            }
            className="btn btn-primary"
          >
            <Plus size={16} />
            <span>Add prerequisite</span>
          </button>
        </div>

        {courseId === prereqCourseId && (
          <div className="admin-note warning">
            Δεν μπορεί ένα course να είναι prerequisite του εαυτού του.
          </div>
        )}
      </section>

      <section className="ui-card">
        <div className="admin-section-head">
          <h2 className="ui-section-title">Prerequisite pairs</h2>
          <div className="ui-muted">{pairs.length} pairs</div>
        </div>

        <div className="admin-card-list">
          {pairs.map((p) => (
            <div key={p.id} className="admin-item-card">
              <div className="admin-item-main">
                <div className="prereq-pair-layout">
                  <div className="prereq-course-box">
                    <div className="prereq-box-label">Course</div>
                    <div className="prereq-box-code">{p.course.code}</div>
                    <div className="prereq-box-title">{p.course.title}</div>
                  </div>

                  <div className="prereq-arrow">
                    <ArrowRight size={18} />
                  </div>

                  <div className="prereq-course-box prereq-source-box">
                    <div className="prereq-box-label">Prerequisite</div>
                    <div className="prereq-box-code">{p.prerequisite.code}</div>
                    <div className="prereq-box-title">{p.prerequisite.title}</div>
                  </div>
                </div>
              </div>

              <div className="admin-item-actions">
                <button
                  onClick={() =>
                    onDelete({
                      course_id: p.course.id,
                      prereq_course_id: p.prerequisite.id,
                    })
                  }
                  disabled={busy}
                  className="btn btn-secondary"
                >
                  <Trash2 size={16} />
                  <span>Delete</span>
                </button>
              </div>
            </div>
          ))}

          {pairs.length === 0 && (
            <div className="admin-empty-state">
              Δεν υπάρχουν prerequisites.
            </div>
          )}
        </div>
      </section>
    </div>
  );
}