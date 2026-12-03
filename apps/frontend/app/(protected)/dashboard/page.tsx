"use client";

import Link from "next/link";
import { useEffect } from "react";
import { useRouter } from "next/navigation";

import { useQuery } from "@tanstack/react-query";

import { getProgress, getNextCourses } from "@/src/lib/api/endpoints";
import { useAuthStore } from "@/src/lib/auth/store";

import {
  GraduationCap,
  Brain,
  Trophy,
  Sparkles,
  BookOpen,
} from "lucide-react";

export default function DashboardPage() {
  const router = useRouter();
  const me = useAuthStore((s) => s.me);

  const isAdmin = me?.role === "admin";
  const hasProgram = !!me?.program_id && !isAdmin;

  useEffect(() => {
    if (isAdmin) {
      router.replace("/admin");
    }
  }, [isAdmin, router]);

  const progressQ = useQuery({
    queryKey: ["progress", me?.program_id],
    queryFn: getProgress,
    enabled: hasProgram,
  });

  const recQ = useQuery({
    queryKey: ["next-courses", me?.program_id],
    queryFn: getNextCourses,
    enabled: hasProgram,
  });

  if (isAdmin) {
    return null;
  }

  const ectsCompleted = progressQ.data?.ects_completed ?? 0;
  const ectsTotal = progressQ.data?.ects_total_program ?? 0;
  const progressPercent =
    ectsTotal > 0 ? Math.round((ectsCompleted / ectsTotal) * 100) : 0;

  const recommendedCourses = recQ.data?.recommended_now ?? [];
  const weakTopics = (recQ.data?.weak_topics ?? []).filter(
    (t) => t && t !== "null"
  );

  return (
    <div className="dashboard-grid">
      <h1 className="dashboard-title">Dashboard</h1>

      <div className="stats-grid">
        <div className="ui-stat-card">
          <GraduationCap size={20} />
          <div className="ui-stat-value">
            {ectsCompleted} / {ectsTotal}
          </div>
          <div className="ui-stat-label">ECTS Completed</div>
        </div>

        <div className="ui-stat-card">
          <Brain size={20} />
          <div className="ui-stat-value">{progressQ.data?.gpa ?? "-"}</div>
          <div className="ui-stat-label">Current GPA</div>
        </div>

        <div className="ui-stat-card">
          <Trophy size={20} />
          <div className="ui-stat-value">{progressPercent}%</div>
          <div className="ui-stat-label">Program Completion</div>
        </div>
      </div>

      <section className="ui-card">
        <h2 className="ui-section-title">Study Progress</h2>

        <div className="progress-bar">
          <div
            className="progress-fill"
            style={{ width: `${progressPercent}%` }}
          />
        </div>

        <div className="ui-muted">
          {ectsCompleted} / {ectsTotal} ECTS completed
        </div>
      </section>

      <section className="ui-card">
        <h2 className="ui-section-title">
          <Sparkles size={18} /> Recommended Courses
        </h2>

        {recommendedCourses.length === 0 && (
          <div className="ui-muted">No recommendations yet</div>
        )}

        <div className="course-list">
          {recommendedCourses.map((c) => (
            <div key={c.id} className="course-card">
              <Link href={`/courses/${c.id}`} className="course-title">
                {c.code} — {c.title}
              </Link>

              <div className="course-meta">
                {c.eligible ? (
                  <span className="ui-badge ui-badge-success">Eligible</span>
                ) : (
                  <span className="ui-badge ui-badge-danger">Not eligible</span>
                )}

                {c.needs_revision && (
                  <span className="ui-badge ui-badge-warning">
                    Needs revision
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="ui-card">
        <h2 className="ui-section-title">
          <BookOpen size={18} /> Weak Topics
        </h2>

        {weakTopics.length === 0 && (
          <div className="ui-muted">No weak topics 🎉</div>
        )}

        <div className="topics-grid">
          {weakTopics.map((topic, i) => (
            <span key={i} className="topic-chip">
              {topic}
            </span>
          ))}
        </div>
      </section>
    </div>
  );
}