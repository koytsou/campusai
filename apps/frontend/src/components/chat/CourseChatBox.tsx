"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Bot, SendHorizonal, Trash2, BookOpenCheck } from "lucide-react";
import { askChat, type ChatAskOut } from "@/src/lib/api/endpoints";
import ChatMarkdown from "@/src/components/chat/ChatMarkdown";

type Props = {
  courseId?: number | null;
  programId?: number | null;
};

type ChatAction = {
  type: string;
  url?: string | null;
  course_id?: number | null;
  topics?: string[] | null;
  label?: string | null;
  payload?: string | null;
};

type Msg = {
  id: string;
  role: "user" | "assistant";
  content: string;
  kind?: "normal" | "typing";
  actions?: ChatAction[];
};

const uid = () => `${Date.now()}-${Math.random().toString(16).slice(2)}`;

const QUICK_PROMPTS = [
  "Πες μου για το μάθημα",
  "Ποια είναι η ύλη;",
  "Ποια είναι τα προαπαιτούμενα;",
  "Σε τι χρησιμεύει αυτό το μάθημα;",
  "Τι πρέπει να διαβάσω πρώτο;",
  "Δείξε μου τα attempts μου",
  "Δείξε μου το τελευταίο attempt",
  "Φτιάξε μου study plan",
];

function isTableLike(text: string) {
  return (
    text.includes("|---") ||
    text.includes("ATTEMPTS") ||
    text.includes("| Attempt |")
  );
}

export default function CourseChatBox({ courseId, programId }: Props) {
  const router = useRouter();

  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [dotCount, setDotCount] = useState(1);

  const bottomRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, loading]);

  useEffect(() => {
    if (!loading) return;

    const interval = window.setInterval(() => {
      setDotCount((prev) => (prev % 3) + 1);
    }, 400);

    return () => window.clearInterval(interval);
  }, [loading]);

  async function submitQuestion(rawQuestion: string) {
    const q = rawQuestion.trim();
    if (!q || loading) return;

    const userMsg: Msg = {
      id: uid(),
      role: "user",
      content: q,
      kind: "normal",
    };

    const typingMsg: Msg = {
      id: uid(),
      role: "assistant",
      content: "CampusAI γράφει...",
      kind: "typing",
    };

    setMessages((prev) => [...prev, userMsg, typingMsg]);
    setQuestion("");
    setLoading(true);

    try {
      const res: ChatAskOut = await askChat({
        question: q,
        mode: "auto",
        course_id: courseId ?? null,
        program_id: programId ?? null,
        include_progress: true,
        top_k: 5,
      });

      setMessages((prev) =>
        prev.map((m) =>
          m.id === typingMsg.id
            ? {
                ...m,
                content: res.answer,
                kind: "normal",
                actions: res.actions ?? [],
              }
            : m
        )
      );
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === typingMsg.id
            ? {
                ...m,
                content:
                  err instanceof Error
                    ? `Σφάλμα: ${err.message}`
                    : "Σφάλμα στο chat",
                kind: "normal",
              }
            : m
        )
      );
    } finally {
      setLoading(false);
      setDotCount(1);
      textareaRef.current?.focus();
    }
  }

  async function onAsk(e?: React.FormEvent) {
    e?.preventDefault();
    await submitQuestion(question);
  }

  function renderAction(action: ChatAction, idx: number, msgId: string) {
    const label =
      action.label?.trim() ||
      (action.type === "start_revision_quiz"
        ? "Ξεκίνα Revision Quiz"
        : action.type === "open_attempts"
        ? "Δες τα attempts"
        : action.type === "ask_followup"
        ? "Συνέχεια"
        : action.type);

    if (action.type === "ask_followup" && action.payload) {
      return (
        <button
          key={`${msgId}-action-${idx}`}
          type="button"
          className="course-chat-action-btn"
          onClick={() => submitQuestion(action.payload || "")}
        >
          → {label}
        </button>
      );
    }

    if (action.type === "open_attempts" && action.url) {
      return (
        <button
          key={`${msgId}-action-${idx}`}
          type="button"
          className="course-chat-action-btn"
          onClick={() => window.location.assign(action.url!)}
        >
          📄 {label}
        </button>
      );
    }

    if (action.type === "start_revision_quiz") {
      const targetCourseId = action.course_id ?? courseId;

      return (
        <button
          key={`${msgId}-action-${idx}`}
          type="button"
          className="course-chat-action-btn course-chat-action-btn-primary"
          onClick={() => {
            if (targetCourseId) {
              router.push(`/quiz/start/revision/${targetCourseId}`);
            }
          }}
        >
          ✨ {label}
        </button>
      );
    }

    return (
      <button
        key={`${msgId}-action-${idx}`}
        type="button"
        className="course-chat-action-btn"
        disabled
      >
        {label}
      </button>
    );
  }

  return (
    <section className="course-chat-box ui-card">
      <div className="course-chat-header">
        <div className="course-chat-title-wrap">
          <div className="course-chat-icon">
            <Bot size={18} />
          </div>

          <div>
            <h2 className="ui-section-title course-chat-title">
              Course AI Assistant
            </h2>
            <div className="course-chat-subtitle">
              Βοηθός για απορίες, κατανόηση, πρόοδο και μελέτη πάνω στο
              συγκεκριμένο μάθημα.
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={() => setMessages([])}
          className="btn btn-secondary course-chat-clear-btn"
          disabled={messages.length === 0}
        >
          <Trash2 size={16} />
          <span>Clear</span>
        </button>
      </div>

      <div className="course-chat-messages">
        {messages.length === 0 && (
          <div className="course-chat-empty">
            <div className="course-chat-empty-title">
              Ρώτησε κάτι για το μάθημα ή διάλεξε ένα prompt:
            </div>

            <div className="course-chat-prompt-grid">
              {QUICK_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  className="course-chat-chip"
                  onClick={() => submitQuestion(prompt)}
                >
                  → {prompt}
                </button>
              ))}
            </div>

            <div className="course-chat-empty-note">
              Παραδείγματα: ύλη, προαπαιτούμενα, attempts, study plan, σε τι
              χρησιμεύει, τι να διαβάσω πρώτο.
            </div>
          </div>
        )}

        {messages.map((m) => (
          <div
            key={m.id}
            className={`chat-row ${m.role === "user" ? "user" : "assistant"}`}
          >
            {m.role === "assistant" && (
              <div className="chat-avatar assistant">
                <Bot size={16} />
              </div>
            )}

            <div
              className={`chat-bubble ${
                m.role === "user" ? "user" : "assistant"
              }`}
            >
              <div className="chat-bubble-label">
                {m.role === "user" ? "Εσύ" : "CampusAI"}
              </div>

              <div
                className={`chat-bubble-text ${
                  isTableLike(m.content) ? "chat-bubble-text-pre" : ""
                }`}
              >
                {m.kind === "typing" ? (
                  `CampusAI γράφει${".".repeat(dotCount)}`
                ) : m.role === "assistant" ? (
                  <ChatMarkdown content={m.content} />
                ) : (
                  <div className="chat-user-text">{m.content}</div>
                )}
              </div>

              {m.role === "assistant" &&
                m.kind !== "typing" &&
                m.actions &&
                m.actions.length > 0 && (
                  <div className="course-chat-chip-row">
                    {m.actions.map((action, idx) =>
                      renderAction(action, idx, m.id)
                    )}
                  </div>
                )}
            </div>

            {m.role === "user" && <div className="chat-avatar user">U</div>}
          </div>
        ))}

        <div ref={bottomRef} />
      </div>

      <form onSubmit={onAsk} className="course-chat-composer">
        <textarea
          ref={textareaRef}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ρώτησε κάτι για το μάθημα, π.χ. τι να διαβάσω πρώτο, τι μου λείπει, πες μου τα attempts..."
          rows={3}
          className="chat-textarea course-chat-textarea"
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              onAsk();
            }
          }}
        />

        <div className="course-chat-actions">
          <button
            type="submit"
            disabled={loading || !question.trim()}
            className="btn btn-primary course-chat-send-btn"
          >
            <SendHorizonal size={16} />
            <span>{loading ? "Αποστολή..." : "Αποστολή"}</span>
          </button>

          <button
            type="button"
            className="btn btn-secondary"
            disabled={loading}
            onClick={() => submitQuestion("Φτιάξε μου study plan")}
          >
            <BookOpenCheck size={16} />
            <span>Study plan</span>
          </button>
        </div>
      </form>
    </section>
  );
}