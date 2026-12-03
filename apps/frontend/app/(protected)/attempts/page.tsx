"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/src/lib/api/client";
import { useAuthStore } from "@/src/lib/auth/store";
import { ClipboardList, Filter, BookOpen, BarChart3, Sparkles } from "lucide-react";

type Attempt = {
  id: number;
  quiz_id: number;
  score: number | null;
};

type QuizDetail = {
  id: number;
  course_id: number;
  difficulty: string;
  mode: string;
  num_questions: number;
  revision_topics: string[];
};

type CourseLite = {
  id: number;
  code: string;
  title: string;
};

const EMPTY_ATTEMPTS: Attempt[] = [];

export default function AttemptsPage() {
  const router = useRouter();
  const me = useAuthStore((s) => s.me);

  const isAdmin = me?.role === "admin";
  const [courseId, setCourseId] = useState<number | "all">("all");
  const [page, setPage] = useState(1);
  const PAGE_SIZE = 6;
  const hasProgram = !!me?.program_id && !isAdmin;

  useEffect(() => {
    if (isAdmin) {
      router.replace("/admin");
    }
  }, [isAdmin, router]);

  const coursesQ = useQuery({
    queryKey: ["courses", me?.program_id],
    queryFn: () => apiFetch<CourseLite[]>(`/courses?program_id=${me?.program_id}`),
    enabled: hasProgram,
  });

  const attemptsQ = useQuery({
    queryKey: ["attempts", courseId],
    queryFn: () => {
      const qs = courseId === "all" ? "" : `?course_id=${courseId}`;
      return apiFetch<Attempt[]>(`/quiz/me${qs}`);
    },
    enabled: hasProgram,
  });

  const allAttempts = attemptsQ.data ?? EMPTY_ATTEMPTS;

  const totalPages = Math.max(1, Math.ceil(allAttempts.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);

  const paginatedAttempts = useMemo(() => {
    const start = (safePage - 1) * PAGE_SIZE;
    return allAttempts.slice(start, start + PAGE_SIZE);
  }, [allAttempts, safePage]);

  useEffect(() => {
    if (isAdmin) return;
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [safePage, isAdmin]);

  const quizIds = useMemo(() => {
    const ids = allAttempts.map((a) => a.quiz_id);
    return Array.from(new Set(ids));
  }, [allAttempts]);

  const quizzesQ = useQuery({
    queryKey: ["attempts-quizzes", quizIds],
    queryFn: async () => {
      const entries = await Promise.all(
        quizIds.map(async (qid) => {
          try {
            const q = await apiFetch<QuizDetail>(`/quiz/${qid}`);
            return [qid, q] as const;
          } catch {
            return [qid, null] as const;
          }
        })
      );
      return new Map<number, QuizDetail | null>(entries);
    },
    enabled: !isAdmin && quizIds.length > 0,
  });

  const courseById = useMemo(() => {
    const m = new Map<number, CourseLite>();
    (coursesQ.data ?? []).forEach((c) => m.set(c.id, c));
    return m;
  }, [coursesQ.data]);

  if (isAdmin) {
    return null;
  }

  if (!hasProgram) {
    return <div style={{ padding: 24 }}>Δεν έχει συνδεθεί πρόγραμμα στον λογαριασμό σου.</div>;
  }

  return (
    <div className="attempts-page">
      <section className="attempts-hero">
        <div className="attempts-hero-icon">
          <ClipboardList size={22} />
        </div>

        <div>
          <h1 className="attempts-title">My Attempts</h1>
          <p className="attempts-subtitle">
            Δες τις τελευταίες προσπάθειές σου σε quiz, την επίδοσή σου και τα σχετικά μαθήματα.
          </p>
        </div>
      </section>

      <section className="ui-card">
        <div className="attempts-toolbar">
          <div className="attempts-toolbar-left">
            <div className="attempts-toolbar-badge">
              <Filter size={16} />
              <span>Filter</span>
            </div>
            <div className="ui-muted">
              Φιλτράρισε τις προσπάθειες ανά μάθημα.
            </div>
          </div>

          <div className="attempts-filter-wrap">
            <label className="attempts-filter-label">Course</label>
            <select
              value={courseId}
              onChange={(e) => {
                const v = e.target.value;
                setCourseId(v === "all" ? "all" : Number(v));
                setPage(1);
              }}
              className="attempts-filter-select"
            >
              <option value="all">All</option>
              {(coursesQ.data ?? []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.code} — {c.title}
                </option>
              ))}
            </select>
          </div>
        </div>
      </section>

      {(attemptsQ.isLoading || coursesQ.isLoading) && (
        <section className="ui-card">
          <div className="ui-muted">Loading attempts...</div>
        </section>
      )}

      {(attemptsQ.isError || coursesQ.isError) && (
        <section className="ui-card">
          <div className="attempts-error">Failed to load attempts/courses.</div>
        </section>
      )}

      {!attemptsQ.isLoading && allAttempts.length === 0 && (
        <section className="ui-card">
          <div className="attempts-empty">
            <div className="attempts-empty-icon">
              <Sparkles size={22} />
            </div>
            <div className="attempts-empty-title">Δεν υπάρχουν attempts ακόμη</div>
            <div className="attempts-empty-text">
              Όταν ολοκληρώσεις quiz, οι προσπάθειές σου θα εμφανιστούν εδώ.
            </div>
          </div>
        </section>
      )}

      <div className="attempts-list">
        {paginatedAttempts.map((a) => {
          const quiz = quizzesQ.data?.get(a.quiz_id) ?? null;
          const course = quiz ? courseById.get(quiz.course_id) : undefined;

          const numericScore = typeof a.score === "number" ? a.score : null;
          const score = numericScore !== null ? `${numericScore}%` : "-";

          const mode = quiz?.mode ?? "-";
          const difficulty = quiz?.difficulty ?? "-";
          const courseLabel = course
            ? `${course.code} — ${course.title}`
            : quiz
              ? `Course #${quiz.course_id}`
              : "-";

          const scoreClass =
            numericScore === null
              ? ""
              : numericScore >= 80
                ? "ui-badge ui-badge-success"
                : numericScore >= 60
                  ? "ui-badge ui-badge-warning"
                  : "ui-badge ui-badge-danger";

          return (
            <article key={a.id} className="attempt-card">
              <div className="attempt-card-top">
                <div>
                  <div className="attempt-course-title">{courseLabel}</div>
                  <div className="attempt-course-subtitle">Attempt #{a.id}</div>
                </div>

                <div className="attempt-badges">
                  <span className={scoreClass || "ui-badge"}>
                    <BarChart3 size={14} />
                    {score}
                  </span>

                  <span className="ui-badge">
                    <Sparkles size={14} />
                    {mode}
                  </span>

                  <span className="ui-badge">
                    <BookOpen size={14} />
                    {difficulty}
                  </span>
                </div>
              </div>

              <div className="attempt-actions">
                <Link href={`/quiz/${a.quiz_id}`} className="btn btn-secondary">
                  View quiz
                </Link>
              </div>
            </article>
          );
        })}
      </div>

      {allAttempts.length > PAGE_SIZE && (
        <section className="ui-card">
          <div className="attempts-pagination">
            <button
              className="btn btn-secondary attempts-page-btn"
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={safePage === 1}
              aria-label="Previous page"
            >
              ←
            </button>

            <div className="attempts-pagination-info">
              Σελίδα {safePage} από {totalPages}
            </div>

            <button
              className="btn btn-secondary attempts-page-btn"
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={safePage === totalPages}
              aria-label="Next page"
            >
              →
            </button>
          </div>
        </section>
      )}
    </div>
  );
}