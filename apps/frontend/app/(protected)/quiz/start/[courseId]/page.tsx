"use client";

import { useEffect, useRef } from "react";
import { useParams, useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { apiFetch } from "@/src/lib/api/client";
import type { QuizDetailResponse } from "@/src/lib/api/endpoints";

export default function StartQuizPage() {
  const params = useParams<{ courseId: string }>();
  const router = useRouter();

  const courseId = Number(params.courseId);
  const didRun = useRef(false);

  const m = useMutation({
    mutationFn: async () => {
      if (!Number.isFinite(courseId) || courseId <= 0) {
        throw new Error("Invalid courseId");
      }

      const quiz = await apiFetch<QuizDetailResponse>("/quiz/generate", {
        method: "POST",
        body: JSON.stringify({
          course_id: courseId,
          difficulty: "auto",
          num_questions: 5,
          include_explanations: true,
          mode: "normal",
        }),
      });

      return quiz;
    },
    onSuccess: (quiz) => {
      router.replace(`/quiz/${quiz.id}`);
    },
  });

  useEffect(() => {
    if (!Number.isFinite(courseId) || courseId <= 0) return;
    if (didRun.current) return;

    didRun.current = true;
    m.mutate();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [courseId]);

  if (!Number.isFinite(courseId) || courseId <= 0) {
    return <div style={{ padding: 24 }}>Invalid courseId.</div>;
  }

  return (
    <div className="quiz-loading-page">
      <div className="ui-card quiz-loading-card">
        <div className="quiz-loading-icon">📝</div>
        <h1 className="quiz-loading-title">Ετοιμάζουμε το quiz σου...</h1>
        <p className="ui-muted">
          Δημιουργούμε ερωτήσεις και προετοιμάζουμε την προσπάθειά σου.
        </p>

        {!m.isError && (
          <div className="quiz-loading-spinner">
            <div className="quiz-spinner" />
          </div>
        )}

        {m.isError && (
          <div className="quiz-loading-error">
            {m.error instanceof Error ? m.error.message : "Unknown error"}
          </div>
        )}
      </div>
    </div>
  );
}