"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";

import { useAuthStore } from "@/src/lib/auth/store";
import {
  adminListAllCourses,
  adminListUserEnrollments,
  adminUpsertUserEnrollment,
  adminDeleteUserEnrollment,
  adminListUsers,
  type AdminEnrollmentOut,
  type AdminCourseOut,
  type AdminUserOut,
} from "@/src/lib/api/endpoints";
import { getErrorMessage } from "@/src/lib/utils/errors";
import {
  UserCog,
  ArrowLeft,
  Plus,
  Trash2,
  Save,
  GraduationCap,
  CheckCircle2,
  CircleDashed,
  XCircle,
} from "lucide-react";

type Status = "enrolled" | "in_progress" | "passed" | "failed";

export default function AdminUserEnrollmentsPage() {
  const router = useRouter();
  const params = useParams<{ userId: string }>();
  const userId = Number(params.userId);

  const me = useAuthStore((s) => s.me);
  const isAdmin = useMemo(() => me?.role === "admin", [me]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [enrollments, setEnrollments] = useState<AdminEnrollmentOut[]>([]);
  const [courses, setCourses] = useState<AdminCourseOut[]>([]);
  const [targetUser, setTargetUser] = useState<AdminUserOut | null>(null);
  const [busyCourseId, setBusyCourseId] = useState<number | null>(null);

  const [newCourseId, setNewCourseId] = useState<number | "">("");
  const [newStatus, setNewStatus] = useState<Status>("enrolled");
  const [newGrade, setNewGrade] = useState<string>("");

  useEffect(() => {
    if (!me) return;
    if (!isAdmin) {
      router.replace("/dashboard");
      return;
    }

    (async () => {
      try {
        setError(null);

        const [enrRes, courseRes, usersRes] = await Promise.all([
          adminListUserEnrollments(userId),
          adminListAllCourses(),
          adminListUsers(),
        ]);

        setEnrollments(enrRes);
        setCourses(courseRes);

        const foundUser = usersRes.find((u) => u.id === userId) ?? null;
        setTargetUser(foundUser);
      } catch (e: unknown) {
        setError(getErrorMessage(e) ?? "Failed to load user grades");
      } finally {
        setLoading(false);
      }
    })();
  }, [me, isAdmin, router, userId]);

  const targetProgramId = useMemo(() => {
    if (!targetUser) return null;
    return "program_id" in targetUser && typeof targetUser.program_id === "number"
      ? targetUser.program_id
      : null;
  }, [targetUser]);

  const enrolledCourseIds = useMemo(() => {
    return new Set(enrollments.map((e) => e.course_id));
  }, [enrollments]);

  const availableCourses = useMemo(() => {
    let next = [...courses];

    if (targetProgramId !== null) {
      next = next.filter((c) => c.program_id === targetProgramId);
    }

    next = next.filter((c) => !enrolledCourseIds.has(c.id));

    next.sort((a, b) => {
      if (a.semester !== b.semester) return a.semester - b.semester;
      const byCode = a.code.localeCompare(b.code, "el");
      if (byCode !== 0) return byCode;
      return a.title.localeCompare(b.title, "el");
    });

    return next;
  }, [courses, enrolledCourseIds, targetProgramId]);

  if (!me) return null;
  if (!isAdmin) return null;
  if (loading) return <div style={{ padding: 24 }}>Φόρτωση...</div>;

  async function saveEnrollment(courseId: number, status: Status, gradeText: string) {
    try {
      setBusyCourseId(courseId);
      setError(null);

      const grade = gradeText.trim() === "" ? null : Number(gradeText);

      const updated = await adminUpsertUserEnrollment(userId, courseId, {
        status,
        grade,
      });

      setEnrollments((prev) => {
        const exists = prev.some((x) => x.course_id === courseId);
        if (exists) {
          return prev.map((x) => (x.course_id === courseId ? updated : x));
        }
        return [...prev, updated].sort((a, b) =>
          a.course_code.localeCompare(b.course_code, "el")
        );
      });

      if (newCourseId === courseId) {
        setNewCourseId("");
        setNewGrade("");
        setNewStatus("enrolled");
      }
    } catch (e: unknown) {
      setError(getErrorMessage(e) ?? "Failed to save enrollment");
    } finally {
      setBusyCourseId(null);
    }
  }

  async function removeEnrollment(courseId: number) {
    if (!confirm("Να διαγραφεί αυτό το enrollment;")) return;

    try {
      setBusyCourseId(courseId);
      setError(null);
      await adminDeleteUserEnrollment(userId, courseId);
      setEnrollments((prev) => prev.filter((x) => x.course_id !== courseId));
    } catch (e: unknown) {
      setError(getErrorMessage(e) ?? "Failed to delete enrollment");
    } finally {
      setBusyCourseId(null);
    }
  }

  return (
    <div className="admin-page">
      <section className="admin-hero">
        <div className="admin-hero-icon">
          <UserCog size={24} />
        </div>

        <div>
          <h1 className="admin-title">User Grades & Courses</h1>
          <p className="admin-subtitle">
            Διαχείριση enrollments, status και βαθμών για τον χρήστη #{userId}.
          </p>
        </div>
      </section>

      <div className="admin-actions-row">
        <Link href="/admin/users" className="btn btn-secondary admin-link-btn">
          <ArrowLeft size={16} />
          <span>Back to Users</span>
        </Link>
      </div>

      {error && <div className="admin-error-banner">{error}</div>}

      <section className="ui-card">
        <div className="admin-section-head">
          <h2 className="ui-section-title">Add course / set grade</h2>
        </div>

        <div className="admin-form-grid">
          <label className="admin-field">
            <span>
              Course
              {targetProgramId !== null ? ` · Program #${targetProgramId}` : ""}
            </span>
            <select
              value={newCourseId}
              onChange={(e) => {
                const value = e.target.value;
                setNewCourseId(value === "" ? "" : Number(value));
              }}
            >
              <option value="">Επέλεξε μάθημα</option>
              {availableCourses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.code} — {c.title} (Semester {c.semester})
                </option>
              ))}
            </select>
          </label>

          <label className="admin-field">
            <span>Status</span>
            <select
              value={newStatus}
              onChange={(e) => setNewStatus(e.target.value as Status)}
            >
              <option value="enrolled">enrolled</option>
              <option value="in_progress">in_progress</option>
              <option value="passed">passed</option>
              <option value="failed">failed</option>
            </select>
          </label>

          <label className="admin-field">
            <span>Grade</span>
            <input
              value={newGrade}
              onChange={(e) => setNewGrade(e.target.value)}
              placeholder="π.χ. 7.5"
            />
          </label>
        </div>

        {availableCourses.length === 0 && (
          <div className="admin-note">
            Δεν υπάρχουν διαθέσιμα μαθήματα για προσθήκη.
            {targetProgramId !== null
              ? " Ο χρήστης έχει ήδη όλα τα μαθήματα του προγράμματός του ή δεν υπάρχουν μαθήματα σε αυτό το πρόγραμμα."
              : " Ο χρήστης δεν έχει συνδεδεμένο πρόγραμμα ή δεν υπάρχουν διαθέσιμα μαθήματα."}
          </div>
        )}

        <div className="admin-actions-row">
          <button
            onClick={() => {
              if (!newCourseId) return;
              saveEnrollment(newCourseId, newStatus, newGrade);
            }}
            className="btn btn-primary"
            disabled={newCourseId === ""}
          >
            <Plus size={16} />
            <span>Save enrollment</span>
          </button>
        </div>
      </section>

      <section className="ui-card">
        <div className="admin-section-head">
          <h2 className="ui-section-title">Current enrollments</h2>
          <div className="ui-muted">{enrollments.length} items</div>
        </div>

        <div className="admin-card-list">
          {enrollments.map((e) => (
            <EnrollmentCard
              key={e.course_id}
              enrollment={e}
              busy={busyCourseId === e.course_id}
              onSave={saveEnrollment}
              onDelete={removeEnrollment}
            />
          ))}

          {enrollments.length === 0 && (
            <div className="admin-empty-state">Δεν υπάρχουν enrollments.</div>
          )}
        </div>
      </section>
    </div>
  );
}

function EnrollmentCard({
  enrollment,
  busy,
  onSave,
  onDelete,
}: {
  enrollment: AdminEnrollmentOut;
  busy: boolean;
  onSave: (courseId: number, status: Status, gradeText: string) => void;
  onDelete: (courseId: number) => void;
}) {
  const [status, setStatus] = useState<Status>(enrollment.status);
  const [grade, setGrade] = useState(
    enrollment.grade == null ? "" : String(enrollment.grade)
  );

  const statusBadge =
    status === "passed"
      ? { label: "Passed", icon: CheckCircle2, className: "ui-badge ui-badge-success" }
      : status === "in_progress"
      ? { label: "In progress", icon: CircleDashed, className: "ui-badge ui-badge-warning" }
      : status === "failed"
      ? { label: "Failed", icon: XCircle, className: "ui-badge ui-badge-danger" }
      : { label: "Enrolled", icon: GraduationCap, className: "ui-badge" };

  const StatusIcon = statusBadge.icon;

  return (
    <div className="admin-item-card">
      <div className="admin-item-main">
        <div className="admin-item-header">
          <div>
            <div className="admin-item-title">
              {enrollment.course_code} — {enrollment.course_title}
            </div>
            <div className="admin-item-subtitle">
              Course ID {enrollment.course_id}
            </div>
          </div>

          <div className="admin-user-badges">
            <span className={statusBadge.className}>
              <StatusIcon size={14} />
              {statusBadge.label}
            </span>

            <span className="ui-badge">
              <GraduationCap size={14} />
              Grade: {grade.trim() === "" ? "-" : grade}
            </span>
          </div>
        </div>

        <div className="admin-inline-form">
          <label className="admin-field">
            <span>Status</span>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value as Status)}
              disabled={busy}
            >
              <option value="enrolled">enrolled</option>
              <option value="in_progress">in_progress</option>
              <option value="passed">passed</option>
              <option value="failed">failed</option>
            </select>
          </label>

          <label className="admin-field">
            <span>Grade</span>
            <input
              value={grade}
              onChange={(e) => setGrade(e.target.value)}
              disabled={busy}
              placeholder="π.χ. 8"
            />
          </label>
        </div>
      </div>

      <div className="admin-item-actions">
        <button
          onClick={() => onSave(enrollment.course_id, status, grade)}
          disabled={busy}
          className="btn btn-secondary"
        >
          <Save size={16} />
          <span>Save</span>
        </button>

        <button
          onClick={() => onDelete(enrollment.course_id)}
          disabled={busy}
          className="btn btn-secondary"
        >
          <Trash2 size={16} />
          <span>Delete</span>
        </button>
      </div>
    </div>
  );
}