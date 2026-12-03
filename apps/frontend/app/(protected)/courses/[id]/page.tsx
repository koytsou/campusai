"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";

import {
  getCourse,
  getMyEnrollments,
  type Enrollment,
} from "@/src/lib/api/endpoints";
import { apiFetch } from "@/src/lib/api/client";
import CourseChatBox from "@/src/components/chat/CourseChatBox";

import {
  BookOpen,
  GraduationCap,
  CheckCircle2,
  AlertTriangle,
  CircleDashed,
  Sparkles,
  ArrowLeft,
  LayoutList,
  FileQuestion,
  FileText,
} from "lucide-react";

/* =========================
   TYPES
========================= */

type CourseResponse = {
  id: number;
  title: string;
  code: string;
  ects: number;
  semester: number;
  program_id: number;
  description?: string | null;
};

type CourseMini = {
  id: number;
  code: string;
  title: string;
  ects?: number | null;
};

type CoursePrereqsDetailsOut = {
  course: CourseResponse;
  prerequisites: CourseMini[];
};

type MissingPrereqOut = {
  id: number;
  code: string;
  title: string;
};

type EligibilityOut = {
  course_id: number;
  course_code: string;
  course_title: string;
  eligible: boolean;
  missing_prereqs: MissingPrereqOut[];
  already_passed?: boolean;
  already_enrolled?: boolean;
  prereq_revision_blocked?: boolean;
  revision_blocked_prereqs?: MissingPrereqOut[];
};

export default function CoursePage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const courseId = Number(params.id);

  const courseQ = useQuery({
    queryKey: ["course", courseId],
    queryFn: () => getCourse(courseId),
    enabled: Number.isFinite(courseId) && courseId > 0,
  });

  const prereqsQ = useQuery({
    queryKey: ["course-prereqs-details", courseId],
    queryFn: () =>
      apiFetch<CoursePrereqsDetailsOut>(`/courses/${courseId}/prereqs-details`),
    enabled: Number.isFinite(courseId) && courseId > 0,
  });

  const eligibilityQ = useQuery({
    queryKey: ["course-eligibility", courseId],
    queryFn: () => apiFetch<EligibilityOut>(`/courses/${courseId}/eligibility`),
    enabled: Number.isFinite(courseId) && courseId > 0,
  });

  const enrollmentsQ = useQuery({
    queryKey: ["my-enrollments"],
    queryFn: getMyEnrollments,
    enabled: Number.isFinite(courseId) && courseId > 0,
  });

  const enrollment = useMemo(() => {
    const rows = enrollmentsQ.data ?? [];
    return rows.find((e: Enrollment) => e.course_id === courseId) ?? null;
  }, [enrollmentsQ.data, courseId]);

  if (!Number.isFinite(courseId) || courseId <= 0) {
    return <div style={{ padding: 24 }}>Invalid course id.</div>;
  }

  if (courseQ.isLoading) {
    return <div style={{ padding: 24 }}>Loading course...</div>;
  }

  if (courseQ.isError || !courseQ.data) {
    return <div style={{ padding: 24 }}>Failed to load course.</div>;
  }

  const course = courseQ.data;
  const prereqs = prereqsQ.data?.prerequisites ?? [];
  const eligibility = eligibilityQ.data;

  function handleStartQuiz() {
    router.push(`/quiz/start/${course.id}`);
  }

  function handleRevisionQuiz() {
    router.push(`/quiz/start/revision/${course.id}`);
  }

  return (
    <div className="course-page">
      <section className="course-hero">
        <div className="course-hero-main">
          <div className="course-hero-badge">
            <BookOpen size={16} />
            <span>Course Overview</span>
          </div>

          <h1 className="course-title">
            {course.code} — {course.title}
          </h1>

          <div className="course-meta-row">
            <span className="ui-badge">
              <GraduationCap size={14} />
              Semester {course.semester}
            </span>

            <span className="ui-badge">
              <Sparkles size={14} />
              {course.ects} ECTS
            </span>
          </div>

          {course.description ? (
            <p className="course-description">{course.description}</p>
          ) : (
            <p className="course-description muted">
              Δεν υπάρχει διαθέσιμη περιγραφή για το μάθημα.
            </p>
          )}
        </div>

        <div className="course-hero-side">
          <div className="course-side-card">
            <div className="course-side-label">Program ID</div>
            <div className="course-side-value">{course.program_id}</div>
          </div>

          <div className="course-side-card">
            <div className="course-side-label">Course ID</div>
            <div className="course-side-value">{course.id}</div>
          </div>
        </div>
      </section>

      <div className="course-info-grid">
        <section className="ui-card">
          <h2 className="ui-section-title">My Status</h2>

          {!enrollment && (
            <div className="course-state-block neutral">
              <CircleDashed size={18} />
              <div>
                <div className="course-state-title">No enrollment yet</div>
                <div className="course-state-text">
                  Δεν υπάρχει ακόμα εγγραφή σου σε αυτό το μάθημα.
                </div>
              </div>
            </div>
          )}

          {enrollment && (
            <div className="course-status-stack">
              <div className="course-status-row">
                <span className="course-label">Status</span>
                <span className="course-value">
                  {enrollment.status === "passed"
                    ? "Passed"
                    : enrollment.status === "in_progress"
                    ? "In progress"
                    : enrollment.status === "enrolled"
                    ? "Enrolled"
                    : enrollment.status}
                </span>
              </div>

              <div className="course-status-row">
                <span className="course-label">Grade</span>
                <span className="course-value">
                  {enrollment.grade !== null && enrollment.grade !== undefined
                    ? enrollment.grade
                    : "-"}
                </span>
              </div>

              {enrollment.status === "passed" && (
                <div className="course-state-block success">
                  <CheckCircle2 size={18} />
                  <div>
                    <div className="course-state-title">Course completed</div>
                    <div className="course-state-text">
                      Έχεις περάσει επιτυχώς το μάθημα.
                    </div>
                  </div>
                </div>
              )}

              {enrollment.status === "in_progress" && (
                <div className="course-state-block warning">
                  <AlertTriangle size={18} />
                  <div>
                    <div className="course-state-title">In progress</div>
                    <div className="course-state-text">
                      Το μάθημα βρίσκεται σε εξέλιξη.
                    </div>
                  </div>
                </div>
              )}

              {enrollment.status === "enrolled" && (
                <div className="course-state-block info">
                  <LayoutList size={18} />
                  <div>
                    <div className="course-state-title">Enrolled</div>
                    <div className="course-state-text">
                      Είσαι δηλωμένος στο μάθημα.
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </section>

        <section className="ui-card">
          <h2 className="ui-section-title">Eligibility</h2>

          {eligibilityQ.isLoading && (
            <div className="ui-muted">Loading eligibility...</div>
          )}

          {eligibilityQ.isError && (
            <div className="course-inline-error">Failed to load eligibility.</div>
          )}

          {eligibility && (
            <div className="course-status-stack">
              <div className="course-status-row">
                <span className="course-label">Eligible now</span>
                <span className="course-value">
                  {eligibility.eligible ? "Yes" : "No"}
                </span>
              </div>

              {eligibility.already_passed && (
                <div className="course-state-block success">
                  <CheckCircle2 size={18} />
                  <div>
                    <div className="course-state-title">Already passed</div>
                    <div className="course-state-text">
                      Το μάθημα έχει ήδη ολοκληρωθεί.
                    </div>
                  </div>
                </div>
              )}

              {eligibility.already_enrolled && (
                <div className="course-state-block info">
                  <LayoutList size={18} />
                  <div>
                    <div className="course-state-title">Already enrolled</div>
                    <div className="course-state-text">
                      Είσαι ήδη δηλωμένος στο μάθημα.
                    </div>
                  </div>
                </div>
              )}

              {eligibility.missing_prereqs?.length > 0 && (
                <div className="course-list-block">
                  <div className="course-list-title">Missing prerequisites</div>
                  <ul className="course-bullet-list">
                    {eligibility.missing_prereqs.map((p) => (
                      <li key={p.id}>
                        {p.code} — {p.title}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {eligibility.prereq_revision_blocked &&
                (eligibility.revision_blocked_prereqs?.length ?? 0) > 0 && (
                  <div className="course-list-block warning">
                    <div className="course-list-title">
                      Revision blocked prerequisites
                    </div>
                    <ul className="course-bullet-list">
                      {eligibility.revision_blocked_prereqs!.map((p) => (
                        <li key={p.id}>
                          {p.code} — {p.title}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
            </div>
          )}
        </section>
      </div>

      <section className="ui-card">
        <h2 className="ui-section-title">Prerequisites</h2>

        {prereqsQ.isLoading && <div className="ui-muted">Loading prerequisites...</div>}
        {prereqsQ.isError && (
          <div className="course-inline-error">Failed to load prerequisites.</div>
        )}

        {!prereqsQ.isLoading && prereqs.length === 0 && (
          <div className="course-state-block neutral">
            <CheckCircle2 size={18} />
            <div>
              <div className="course-state-title">No prerequisites</div>
              <div className="course-state-text">
                Το μάθημα δεν έχει προαπαιτούμενα.
              </div>
            </div>
          </div>
        )}

        {prereqs.length > 0 && (
          <div className="course-prereq-grid">
            {prereqs.map((p) => (
              <div key={p.id} className="course-prereq-card">
                <div className="course-prereq-code">{p.code}</div>
                <div className="course-prereq-title">{p.title}</div>
              </div>
            ))}
          </div>
        )}
      </section>

      <CourseChatBox courseId={course.id} programId={course.program_id} />

      <section className="ui-card">
        <h2 className="ui-section-title">Actions</h2>

        <div className="course-actions">
          <button onClick={handleStartQuiz} className="btn btn-primary">
            <FileQuestion size={16} />
            <span>Start Quiz</span>
          </button>

          <button onClick={handleRevisionQuiz} className="btn btn-secondary">
            <Sparkles size={16} />
            <span>Start Revision Quiz</span>
          </button>

          <Link href="/attempts" className="btn btn-secondary course-link-btn">
            <LayoutList size={16} />
            <span>View Attempts</span>
          </Link>
          <Link
            href={`/courses/${course.id}/materials`}
            className="btn btn-secondary course-link-btn"
          >
            <FileText size={16} />
            <span>Course Materials</span>
          </Link>
        </div>
      </section>

      <div className="course-bottom-nav">
        <Link href="/programs" className="btn btn-secondary course-link-btn">
          <ArrowLeft size={16} />
          <span>Back to Programs</span>
        </Link>

        <Link href="/dashboard" className="btn btn-secondary course-link-btn">
          <ArrowLeft size={16} />
          <span>Back to Dashboard</span>
        </Link>
      </div>
    </div>
  );
}