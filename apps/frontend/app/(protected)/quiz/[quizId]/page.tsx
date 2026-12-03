"use client";

import { useMemo, useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/src/lib/api/client";
import { RotateCcw, ArrowLeft, RefreshCw } from "lucide-react";

type QuizQuestion = {
  id: number;
  question_text: string;
  options: Record<"A" | "B" | "C" | "D", string>;
  explanation?: string | null;
  topic?: string | null;
};

type QuizDetail = {
  id: number;
  course_id: number;
  difficulty: string;
  mode: "normal" | "revision" | string;
  num_questions: number;
  revision_topics?: Array<string | null> | null;
  questions: QuizQuestion[];
};

type SubmitQuizIn = {
  answers: Record<number, string>;
};

type SubmitResult = {
  question_id: number;
  selected_option: string | null;
  correct_option: string;
  is_correct: boolean;
  explanation?: string | null;
  topic?: string | null;
};

type SubmitQuizOut = {
  quiz_id: number;
  score: number;
  total_questions: number;
  correct_count: number;
  results: SubmitResult[];
};

export default function QuizAttemptPage() {
  const params = useParams<{ quizId: string }>();
  const quizId = Number(params.quizId);

  const router = useRouter();
  const search = useSearchParams();
  const courseIdFromQuery = Number(search.get("courseId") || "0");

  const queryClient = useQueryClient();

  const quizQ = useQuery({
    queryKey: ["quiz", quizId],
    queryFn: () => apiFetch<QuizDetail>(`/quiz/${quizId}`),
    enabled: Number.isFinite(quizId) && quizId > 0,
  });

  const [answers, setAnswers] = useState<Record<number, string>>({});

  const submitM = useMutation({
    mutationFn: async () =>
      apiFetch<SubmitQuizOut>(`/quiz/${quizId}/submit`, {
        method: "POST",
        body: JSON.stringify({ answers } satisfies SubmitQuizIn),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["progress"] });
      queryClient.invalidateQueries({ queryKey: ["recommendations"] });
      queryClient.invalidateQueries({ queryKey: ["next-courses"] });
    },
  });

  const canSubmit = useMemo(() => {
    const q = quizQ.data?.questions ?? [];
    return q.length > 0 && q.every((qq) => !!answers[qq.id]);
  }, [quizQ.data, answers]);

  if (quizQ.isLoading) {
    return (
      <div className="quiz-loading-page">
        <div className="ui-card quiz-loading-card">
          <div className="quiz-loading-icon">📘</div>
          <h1 className="quiz-loading-title">Φορτώνουμε το quiz...</h1>
          <p className="ui-muted">Οι ερωτήσεις ετοιμάζονται.</p>

          <div className="quiz-loading-spinner">
            <div className="quiz-spinner" />
          </div>
        </div>
      </div>
    );
  }
  if (quizQ.isError) return <div style={{ padding: 24 }}>Failed to load quiz.</div>;
  if (!quizQ.data) return <div style={{ padding: 24 }}>No quiz data.</div>;

  const quiz = quizQ.data;

  const revisionTopics = (quiz.revision_topics ?? []).filter(
    (t): t is string => typeof t === "string" && t.trim().length > 0
  );

  if (submitM.isSuccess) {
    return (
      <QuizResultsView
        quiz={quiz}
        data={submitM.data}
        onBackToCourse={() => router.push(`/courses/${quiz.course_id}`)}
        onRetryRevision={() => router.push(`/quiz/start/revision/${quiz.course_id}`)}
        onNewQuiz={() => router.push(`/quiz/start/${quiz.course_id}`)}
      />
    );
  }

  return (
    <div className="quiz-page">
      <header className="quiz-header">
        <h1 className="quiz-title">Quiz #{quiz.id}</h1>

        <div className="quiz-meta">
          Mode: {quiz.mode} • Difficulty: {quiz.difficulty} • Questions: {quiz.num_questions}
        </div>

        {revisionTopics.length > 0 && (
          <div className="quiz-meta">
            Revision topics: {revisionTopics.join(", ")}
          </div>
        )}

        {courseIdFromQuery > 0 && courseIdFromQuery !== quiz.course_id && (
          <div className="quiz-meta">
            Note: courseId query param differs ({courseIdFromQuery})
          </div>
        )}
      </header>

      {quiz.questions.map((q, idx) => (
        <div key={q.id} className="quiz-question-card">
          <div>
            <div className="quiz-question-title">
              {idx + 1}. {q.question_text}
            </div>
            <div className="quiz-topic">Topic: {q.topic ?? "-"}</div>
          </div>

          <div className="quiz-options">
            {Object.entries(q.options).map(([key, text]) => {
              const k = key as "A" | "B" | "C" | "D";
              const checked = answers[q.id] === k;

              return (
                <label
                  key={k}
                  className={`quiz-option ${checked ? "selected" : ""}`}
                >
                  <input
                    type="radio"
                    name={`q-${q.id}`}
                    value={k}
                    checked={checked}
                    onChange={() =>
                      setAnswers((prev) => ({ ...prev, [q.id]: k }))
                    }
                  />

                  <div className="quiz-option-content">
                    <div className="quiz-option-key">{k}.</div>
                    <div className="quiz-option-text">{text}</div>
                  </div>
                </label>
              );
            })}
          </div>
        </div>
      ))}

      {submitM.isError && (
        <div className="quiz-error">
          Submit failed:{" "}
          {submitM.error instanceof Error ? submitM.error.message : "unknown error"}
        </div>
      )}

      <div className="quiz-submit-row">
        <button
          disabled={!canSubmit || submitM.isPending}
          onClick={() => submitM.mutate()}
          className="btn btn-primary quiz-submit-btn"
        >
          {submitM.isPending ? "Submitting…" : "Submit Quiz"}
        </button>

        {!canSubmit && (
          <div className="quiz-submit-note">
            Απάντησε όλες τις ερωτήσεις για να κάνεις submit.
          </div>
        )}
      </div>
    </div>
  );
}

function QuizResultsView({
  quiz,
  data,
  onBackToCourse,
  onRetryRevision,
  onNewQuiz,
}: {
  quiz: QuizDetail;
  data: SubmitQuizOut;
  onBackToCourse: () => void;
  onRetryRevision: () => void;
  onNewQuiz: () => void;
}) {
  const percentage = data.score;

  let performanceLabel = "Needs improvement";
  if (percentage >= 80) performanceLabel = "Excellent";
  else if (percentage >= 60) performanceLabel = "Good";

  const isRevision = quiz.mode === "revision";
  const clearedRevision = isRevision && percentage >= 60;

  return (
    <div className="quiz-results-page">
      <div className="quiz-result-summary">
        <div className="quiz-score">Score: {percentage}%</div>
        <div className="quiz-performance">{performanceLabel}</div>

        {isRevision && (
          <div className="quiz-revision-status">
            {clearedRevision
              ? "✅ Revision cleared (score ≥ 60)"
              : "❌ Revision not cleared yet (score < 60)"}
          </div>
        )}

        <div className="quiz-actions">
          <button onClick={onBackToCourse} className="btn btn-secondary">
            <ArrowLeft size={16} />
            <span>Back to Course</span>
          </button>

          {isRevision && !clearedRevision && (
            <button onClick={onRetryRevision} className="btn btn-secondary">
              <RefreshCw size={16} />
              <span>Retry Revision Quiz</span>
            </button>
          )}

          {!isRevision && (
            <button onClick={onNewQuiz} className="btn btn-secondary">
              <RotateCcw size={16} />
              <span>New Quiz</span>
            </button>
          )}
        </div>
      </div>

      <div className="quiz-result-list">
        {data.results.map((r, index) => (
          <div
            key={r.question_id}
            className={`quiz-result-card ${r.is_correct ? "correct" : "wrong"}`}
          >
            <div className="quiz-result-question">Question {index + 1}</div>

            <div className="quiz-result-line">
              <strong>Your answer:</strong> {r.selected_option ?? "-"}
            </div>

            <div className="quiz-result-line">
              <strong>Correct answer:</strong> {r.correct_option ?? "-"}
            </div>

            <div className="quiz-result-line">
              {r.is_correct ? "✅ Correct" : "❌ Incorrect"}
            </div>

            {r.explanation && (
              <div className="quiz-result-explanation">{r.explanation}</div>
            )}

            <div className="quiz-topic">Topic: {r.topic ?? "-"}</div>
          </div>
        ))}
      </div>
    </div>
  );
}