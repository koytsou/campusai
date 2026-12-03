"use client";

import { useEffect, useMemo, useState } from "react";
import { useParams, useRouter } from "next/navigation";

import { useAuthStore } from "@/src/lib/auth/store";
import {
  adminCourseDeleteInfo,
  adminCreateCourse,
  adminDeleteCourse,
  adminListCourses,
  adminUpdateCourse,
  adminUploadCourseMaterial,
  AdminCourseOut,
} from "@/src/lib/api/endpoints";
import { getErrorMessage } from "@/src/lib/utils/errors";
import {
  BookOpen,
  Plus,
  Upload,
  Trash2,
  Files,
  CalendarRange,
  Sigma,
} from "lucide-react";

export default function AdminProgramCoursesPage() {
  const router = useRouter();
  const params = useParams<{ programId: string }>();
  const programId = Number(params.programId);

  const me = useAuthStore((s) => s.me);
  const isAdmin = useMemo(() => me?.role === "admin", [me]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [courses, setCourses] = useState<AdminCourseOut[]>([]);

  // create form
  const [code, setCode] = useState("");
  const [title, setTitle] = useState("");
  const [semester, setSemester] = useState<number>(1);
  const [ects, setEcts] = useState<number>(6);
  const [description, setDescription] = useState("");

  const [busyId, setBusyId] = useState<number | null>(null);
  const [uploadingCourseId, setUploadingCourseId] = useState<number | null>(
    null
  );

  // upload state per course
  const [uploadTitleByCourse, setUploadTitleByCourse] = useState<
    Record<number, string>
  >({});
  const [uploadFileByCourse, setUploadFileByCourse] = useState<
    Record<number, File | null>
  >({});

  useEffect(() => {
    if (!me) return;
    if (!isAdmin) {
      router.replace("/dashboard");
      return;
    }

    async function load() {
      setError(null);
      setLoading(true);
      try {
        const res = await adminListCourses(programId);
        setCourses(res);
      } catch (e: unknown) {
        setError(getErrorMessage(e) ?? "Failed to load courses");
      } finally {
        setLoading(false);
      }
    }

    load();
  }, [me, isAdmin, router, programId]);

  if (!me) return null;
  if (!isAdmin) return null;

  async function onCreate() {
    setError(null);
    try {
      const created = await adminCreateCourse({
        program_id: programId,
        code: code.trim(),
        title: title.trim(),
        semester,
        ects,
        description: description.trim() ? description.trim() : null,
      });

      setCourses((prev) => {
        const next = [created, ...prev];
        next.sort(
          (a, b) => a.semester - b.semester || a.code.localeCompare(b.code)
        );
        return next;
      });

      setCode("");
      setTitle("");
      setSemester(1);
      setEcts(6);
      setDescription("");
    } catch (e: unknown) {
      setError(getErrorMessage(e) ?? "Failed to create course");
    }
  }

  async function onDelete(courseId: number) {
    setError(null);
    setBusyId(courseId);

    try {
      const info = await adminCourseDeleteInfo(courseId);

      const blockers: string[] = [];
      if (info.blocking_prereq_for_courses.length > 0) {
        blockers.push(
          `Χρησιμοποιείται ως prerequisite από:\n` +
            info.blocking_prereq_for_courses
              .map((c) => `- ${c.code} (${c.id})`)
              .join("\n")
        );
      }
      if (info.enrollments_count > 0)
        blockers.push(`Enrollments: ${info.enrollments_count}`);
      if (info.quizzes_count > 0)
        blockers.push(`Quizzes: ${info.quizzes_count}`);

      if (blockers.length === 0) {
        if (!confirm("Να διαγραφεί το course;")) return;
        await adminDeleteCourse(courseId, false);
        setCourses((prev) => prev.filter((c) => c.id !== courseId));
        return;
      }

      const msg =
        `⚠️ Δεν μπορεί να διαγραφεί “καθαρά” γιατί υπάρχουν εξαρτήσεις:\n\n` +
        blockers.join("\n\n") +
        `\n\nΘες FORCE DELETE; (θα σβήσει και εξαρτώμενα δεδομένα)`;

      const force = confirm(msg);
      if (!force) return;

      await adminDeleteCourse(courseId, true);
      setCourses((prev) => prev.filter((c) => c.id !== courseId));
    } catch (e: unknown) {
      setError(getErrorMessage(e) ?? "Failed to delete course");
    } finally {
      setBusyId(null);
    }
  }

  async function onUpdate(courseId: number, patch: Partial<AdminCourseOut>) {
    setError(null);
    setBusyId(courseId);
    try {
      const updated = await adminUpdateCourse(courseId, {
        ects: patch.ects,
        semester: patch.semester,
      });
      setCourses((prev) => prev.map((c) => (c.id === courseId ? updated : c)));
    } catch (e: unknown) {
      setError(getErrorMessage(e) ?? "Failed to update course");
    } finally {
      setBusyId(null);
    }
  }

  async function onUploadMaterial(courseId: number) {
    setError(null);
    setUploadingCourseId(courseId);

    const t = (uploadTitleByCourse[courseId] ?? "").trim();
    const f = uploadFileByCourse[courseId];

    if (!t) {
      setError("Βάλε τίτλο για το material.");
      setUploadingCourseId(null);
      return;
    }

    if (!f) {
      setError("Διάλεξε αρχείο (pdf/pptx).");
      setUploadingCourseId(null);
      return;
    }

    try {
      await adminUploadCourseMaterial(courseId, t, f);

      setUploadTitleByCourse((prev) => ({ ...prev, [courseId]: "" }));
      setUploadFileByCourse((prev) => ({ ...prev, [courseId]: null }));

      alert("✅ Upload ολοκληρώθηκε.");
    } catch (e: unknown) {
      setError(getErrorMessage(e) ?? "Failed to upload material");
    } finally {
      setUploadingCourseId(null);
    }
  }

  if (loading) return <div style={{ padding: 24 }}>Φόρτωση...</div>;

  return (
    <div className="admin-page">
      <section className="admin-hero">
        <div className="admin-hero-icon">
          <BookOpen size={24} />
        </div>

        <div>
          <h1 className="admin-title">Program Courses</h1>
          <p className="admin-subtitle">
            Διαχείριση μαθημάτων του προγράμματος #{programId}, ενημέρωση
            semester / ECTS και upload εκπαιδευτικού υλικού.
          </p>
        </div>
      </section>

      {error && <div className="admin-error-banner">{error}</div>}

      <section className="ui-card">
        <div className="admin-section-head">
          <h2 className="ui-section-title">Create course</h2>
        </div>

        <div className="admin-form-grid">
          <label className="admin-field">
            <span>Code</span>
            <input
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="CS101"
            />
          </label>

          <label className="admin-field">
            <span>Title</span>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Introduction to Programming"
            />
          </label>

          <label className="admin-field">
            <span>Semester</span>
            <input
              type="number"
              min={1}
              value={semester}
              onChange={(e) => setSemester(Number(e.target.value))}
            />
          </label>

          <label className="admin-field">
            <span>ECTS</span>
            <input
              type="number"
              min={0}
              value={ects}
              onChange={(e) => setEcts(Number(e.target.value))}
            />
          </label>

          <label className="admin-field admin-field-full">
            <span>Description</span>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={4}
              placeholder="Short description for the course"
            />
          </label>
        </div>

        <div className="admin-actions-row">
          <button
            type="button"
            onClick={onCreate}
            className="btn btn-primary"
            disabled={!code.trim() || !title.trim()}
          >
            <Plus size={16} />
            <span>Create course</span>
          </button>
        </div>
      </section>

      <section className="ui-card">
        <div className="admin-section-head">
          <h2 className="ui-section-title">Courses</h2>
          <div className="ui-muted">{courses.length} courses</div>
        </div>

        <div className="admin-card-list">
          {courses.map((c) => {
            const uploadTitle = uploadTitleByCourse[c.id] ?? "";
            const uploadFile = uploadFileByCourse[c.id];
            const isUploading = uploadingCourseId === c.id;

            const uploadDisabled =
              isUploading || busyId === c.id || !uploadTitle.trim() || !uploadFile;

            return (
              <div key={c.id} className="admin-item-card">
                <div className="admin-item-main">
                  <div className="admin-item-header">
                    <div>
                      <div className="admin-item-title">
                        {c.code} — {c.title}
                      </div>
                      <div className="admin-item-subtitle">Course ID {c.id}</div>
                    </div>

                    <div className="admin-user-badges">
                      <span className="ui-badge">
                        <CalendarRange size={14} />
                        Semester {c.semester}
                      </span>

                      <span className="ui-badge">
                        <Sigma size={14} />
                        {c.ects} ECTS
                      </span>
                    </div>
                  </div>

                  <div className="admin-inline-form">
                    <label className="admin-field">
                      <span>Semester</span>
                      <input
                        type="number"
                        min={1}
                        value={c.semester}
                        onChange={(e) => {
                          const v = Number(e.target.value);
                          setCourses((prev) =>
                            prev.map((x) =>
                              x.id === c.id ? { ...x, semester: v } : x
                            )
                          );
                        }}
                        onBlur={() => onUpdate(c.id, { semester: c.semester })}
                        disabled={busyId === c.id}
                      />
                    </label>

                    <label className="admin-field">
                      <span>ECTS</span>
                      <input
                        type="number"
                        min={0}
                        value={c.ects}
                        onChange={(e) => {
                          const v = Number(e.target.value);
                          setCourses((prev) =>
                            prev.map((x) =>
                              x.id === c.id ? { ...x, ects: v } : x
                            )
                          );
                        }}
                        onBlur={() => onUpdate(c.id, { ects: c.ects })}
                        disabled={busyId === c.id}
                      />
                    </label>
                  </div>

                  <div className="admin-upload-box">
                    <div className="admin-upload-head">
                      <div className="admin-upload-title">
                        <Upload size={16} />
                        <span>Course material upload</span>
                      </div>
                      <div className="ui-muted">PDF / PPTX</div>
                    </div>

                    <div className="admin-form-grid">
                      <label className="admin-field">
                        <span>Material title</span>
                        <input
                          value={uploadTitle}
                          onChange={(e) =>
                            setUploadTitleByCourse((prev) => ({
                              ...prev,
                              [c.id]: e.target.value,
                            }))
                          }
                          placeholder="π.χ. Lecture 1"
                          disabled={busyId === c.id || isUploading}
                        />
                      </label>

                      <label className="admin-field">
                        <span>File</span>
                        <input
                          type="file"
                          accept=".pdf,.pptx,application/pdf,application/vnd.openxmlformats-officedocument.presentationml.presentation"
                          onChange={(e) => {
                            const f = e.target.files?.[0] ?? null;
                            setUploadFileByCourse((prev) => ({
                              ...prev,
                              [c.id]: f,
                            }));
                          }}
                          disabled={busyId === c.id || isUploading}
                        />
                      </label>
                    </div>

                    <div className="admin-actions-row">
                      <button
                        type="button"
                        onClick={() => onUploadMaterial(c.id)}
                        disabled={uploadDisabled}
                        className="btn btn-secondary"
                        title={
                          isUploading
                            ? "Γίνεται upload..."
                            : uploadDisabled
                            ? "Συμπλήρωσε τίτλο και διάλεξε αρχείο για να ενεργοποιηθεί."
                            : "Upload material"
                        }
                      >
                        <Upload size={16} />
                        <span>
                          {isUploading ? "Uploading..." : "Upload material"}
                        </span>
                      </button>
                    </div>

                    {isUploading && (
                      <div className="admin-upload-progress">
                        <span className="admin-upload-spinner" />
                        <span>Γίνεται upload του αρχείου...</span>
                      </div>
                    )}

                    {uploadFile && !isUploading && (
                      <div className="admin-upload-selected">
                        Επιλεγμένο: {uploadFile.name} (
                        {Math.round(uploadFile.size / 1024)} KB)
                      </div>
                    )}
                  </div>
                </div>

                <div className="admin-item-actions">
                  <button
                    type="button"
                    onClick={() =>
                      router.push(
                        `/admin/programs/${programId}/courses/${c.id}/materials`
                      )
                    }
                    className="btn btn-secondary"
                  >
                    <Files size={16} />
                    <span>Materials</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => onDelete(c.id)}
                    disabled={busyId === c.id}
                    className="btn btn-secondary"
                  >
                    <Trash2 size={16} />
                    <span>Delete</span>
                  </button>
                </div>
              </div>
            );
          })}

          {courses.length === 0 && (
            <div className="admin-empty-state">Δεν υπάρχουν courses.</div>
          )}
        </div>

        
      </section>
    </div>
  );
}