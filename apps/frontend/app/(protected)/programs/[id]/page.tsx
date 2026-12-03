"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/src/lib/api/client";
import { getMyEnrollments, type Enrollment } from "@/src/lib/api/endpoints";
import { useAuthStore } from "@/src/lib/auth/store";

import {
  GraduationCap,
  Sparkles,
  Lock,
  CheckCircle2,
  CircleDashed,
  BookOpen,
  Layers3,
} from "lucide-react";

/* ===========================
   TYPES
=========================== */

type ProgramInfo = {
  id: number;
  code: string;
  title: string;
  ects_required: number;
};

type CourseBasic = {
  id: number;
  code: string;
  title: string;
  ects: number;
};

type ProgramDashboardResponse = {
  program: ProgramInfo;
  semesters: Record<string, CourseBasic[]>;
};

type RecCourse = {
  id: number;
  eligible: boolean;
  needs_revision: boolean;
  last_quiz_score?: number | null;
  revision_topics?: string[];
};

type RecommendationsResponse = {
  recommended_now: RecCourse[];
  to_unlock: RecCourse[];
  weak_topics: string[];
};

/* ===========================
   PAGE
=========================== */

export default function ProgramDashboardPage() {
  const params = useParams<{ id: string }>();
  const me = useAuthStore((s) => s.me);

  const programId = Number(params.id);
  const isValidProgramId = Number.isFinite(programId) && programId > 0;

  const dashQ = useQuery({
    queryKey: ["program-dashboard", programId],
    queryFn: () =>
      apiFetch<ProgramDashboardResponse>(`/programs/${programId}/dashboard`),
    enabled: isValidProgramId,
  });

  const recQ = useQuery({
    queryKey: ["recommendations", programId],
    queryFn: () =>
      apiFetch<RecommendationsResponse>(
        `/recommendations/next-courses?program_id=${programId}`
      ),
    enabled: isValidProgramId,
  });

  const enrollmentsQ = useQuery({
    queryKey: ["enrollments"],
    queryFn: getMyEnrollments,
    enabled: isValidProgramId,
  });

  if (!isValidProgramId) {
    return <div style={{ padding: 24 }}>Invalid program id.</div>;
  }

  if (!me) {
    return <div style={{ padding: 24 }}>Loading profile...</div>;
  }

  if (dashQ.isLoading) {
    return <div style={{ padding: 24 }}>Loading program...</div>;
  }

  if (dashQ.isError || !dashQ.data) {
    return <div style={{ padding: 24 }}>Failed to load program.</div>;
  }

  const { program, semesters } = dashQ.data;

  const recommendedNowIds = recQ.data?.recommended_now?.map((c) => c.id) ?? [];
  const toUnlockIds = recQ.data?.to_unlock?.map((c) => c.id) ?? [];

  const enrollmentByCourse = new Map<number, Enrollment>(
    (enrollmentsQ.data ?? []).map((e) => [e.course_id, e])
  );

  return (
    <div className="program-page">
      <section className="program-hero">
        <div className="program-hero-main">
          <div className="program-hero-badge">
            <GraduationCap size={16} />
            <span>Program Overview</span>
          </div>

          <h1 className="program-title">{program.title}</h1>

          <div className="program-meta">
            <span className="ui-badge">
              <BookOpen size={14} />
              {program.code}
            </span>

            <span className="ui-badge">
              <Sparkles size={14} />
              ECTS required: {program.ects_required}
            </span>
          </div>
        </div>

        <div className="program-hero-side">
          <div className="program-side-card">
            <div className="program-side-label">Total semesters</div>
            <div className="program-side-value">{Object.keys(semesters).length}</div>
          </div>

          <div className="program-side-card">
            <div className="program-side-label">Program ID</div>
            <div className="program-side-value">{program.id}</div>
          </div>
        </div>
      </section>

      {recQ.isLoading && (
        <div className="ui-card">
          <div className="ui-muted">Loading recommendations...</div>
        </div>
      )}

      {recQ.isError && (
        <div className="ui-card">
          <div className="program-inline-error">Failed to load recommendations.</div>
        </div>
      )}

      {enrollmentsQ.isError && (
        <div className="ui-card">
          <div className="program-inline-error">Failed to load enrollments.</div>
        </div>
      )}

      <div className="program-semester-list">
        {Object.entries(semesters).map(([semester, courses]) => (
          <section key={semester} className="ui-card">
            <div className="program-semester-header">
              <div className="program-semester-title-wrap">
                <div className="program-semester-icon">
                  <Layers3 size={18} />
                </div>
                <div>
                  <h2 className="program-semester-title">Semester {semester}</h2>
                  <div className="program-semester-subtitle">
                    {courses.length} course{courses.length !== 1 ? "s" : ""}
                  </div>
                </div>
              </div>
            </div>

            <div className="program-courses-grid">
              {courses.map((course) => {
                const isRecommended = recommendedNowIds.includes(course.id);
                const isLocked = toUnlockIds.includes(course.id);

                const recInfo =
                  recQ.data?.recommended_now.find((c) => c.id === course.id) ??
                  recQ.data?.to_unlock.find((c) => c.id === course.id);

                const enr = enrollmentByCourse.get(course.id);

                return (
                  <div key={course.id} className="program-course-card">
                    <div className="program-course-top">
                      <div>
                        <div className="program-course-code">{course.code}</div>
                        <div className="program-course-title">{course.title}</div>
                      </div>

                      <div className="program-course-ects">{course.ects} ECTS</div>
                    </div>

                    <div className="program-course-badges">
                      {isRecommended && (
                        <span className="ui-badge ui-badge-success">
                          <Sparkles size={14} />
                          Recommended
                        </span>
                      )}

                      {isLocked && (
                        <span className="ui-badge ui-badge-danger">
                          <Lock size={14} />
                          Locked
                        </span>
                      )}

                      {enr?.status === "passed" && (
                        <span className="ui-badge ui-badge-success">
                          <CheckCircle2 size={14} />
                          Passed
                        </span>
                      )}

                      {enr?.status === "in_progress" && (
                        <span className="ui-badge ui-badge-warning">
                          <CircleDashed size={14} />
                          In progress
                        </span>
                      )}

                      {enr?.status === "enrolled" && (
                        <span className="ui-badge">
                          <BookOpen size={14} />
                          Enrolled
                        </span>
                      )}
                    </div>

                    <div className="program-course-details">
                      {recInfo?.needs_revision && (
                        <div className="program-course-note warning">
                          ⚠ Needs revision
                          {recInfo.last_quiz_score !== null &&
                            recInfo.last_quiz_score !== undefined && (
                              <span> • score: {recInfo.last_quiz_score}</span>
                            )}
                        </div>
                      )}

                      {recInfo?.revision_topics?.length ? (
                        <div className="program-course-note">
                          <strong>Revision topics:</strong>{" "}
                          {recInfo.revision_topics.join(", ")}
                        </div>
                      ) : null}
                    </div>

                    <div className="program-course-actions">
                      <Link href={`/courses/${course.id}`} className="btn btn-secondary program-link-btn">
                        {isLocked ? "View course (Locked)" : "View course"}
                      </Link>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}