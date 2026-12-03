"use client";

import { useEffect, useRef, useState } from "react";
import {
  Bot,
  SendHorizonal,
  Trash2,
  MessageSquareText,
  BookOpenCheck,
} from "lucide-react";
import { apiFetch } from "@/src/lib/api/client";
import ChatMarkdown from "@/src/components/chat/ChatMarkdown";

type AITextOut = {
  text: string;
};

type Props = {
  docId: number;
};

type Msg = {
  id: string;
  role: "user" | "assistant";
  content: string;
  kind?: "normal" | "typing";
};

const uid = () => `${Date.now()}-${Math.random().toString(16).slice(2)}`;

const QUICK_PROMPTS = [
  "Δώσε μου μια σύντομη περίληψη",
  "Ποια είναι τα βασικά σημεία του εγγράφου;",
  "Εξήγησέ μου αυτή την έννοια απλά",
  "Τι πρέπει να κρατήσω για διάβασμα;",
  "Βγάλε μου βασικούς όρους και έννοιες",
  "Φτιάξε μου σύντομες σημειώσεις μελέτης",
];

function isStructuredText(text: string) {
  return (
    text.includes("|---") ||
    text.includes("- ") ||
    text.includes("1. ") ||
    text.includes("2. ")
  );
}

export default function DocumentChatBox({ docId }: Props) {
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
      const res = await apiFetch<AITextOut>(`/documents/${docId}/ask`, {
        method: "POST",
        body: JSON.stringify({ question: q }),
      });

      setMessages((prev) =>
        prev.map((m) =>
          m.id === typingMsg.id
            ? {
                ...m,
                content: res.text,
                kind: "normal",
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

  return (
    <section className="document-chat-box ui-card">
      <div className="document-chat-header">
        <div className="document-chat-title-wrap">
          <div className="document-chat-icon">
            <MessageSquareText size={18} />
          </div>

          <div>
            <h2 className="ui-section-title document-chat-title">
              Ask AI about this document
            </h2>
            <div className="document-chat-subtitle">
              Βοηθός κατανόησης και μελέτης για το συγκεκριμένο έγγραφο.
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={() => setMessages([])}
          className="btn btn-secondary document-chat-clear-btn"
          disabled={messages.length === 0}
        >
          <Trash2 size={16} />
          <span>Clear</span>
        </button>
      </div>

      <div className="document-chat-messages">
        {messages.length === 0 && (
          <div className="document-chat-empty">
            <div className="document-chat-empty-title">
              Δοκίμασε ένα prompt για το έγγραφο:
            </div>

            <div className="document-chat-prompt-grid">
              {QUICK_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  className="document-chat-chip"
                  onClick={() => submitQuestion(prompt)}
                >
                  → {prompt}
                </button>
              ))}
            </div>

            <div className="document-chat-empty-note">
              Ιδανικό για σύνοψη, εξήγηση εννοιών, βασικά σημεία και βοήθεια στο
              διάβασμα.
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
                  isStructuredText(m.content) ? "chat-bubble-text-pre" : ""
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
            </div>

            {m.role === "user" && <div className="chat-avatar user">U</div>}
          </div>
        ))}

        <div ref={bottomRef} />
      </div>

      <form onSubmit={onAsk} className="document-chat-composer">
        <textarea
          ref={textareaRef}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Π.χ. Δώσε μου περίληψη, εξήγησέ μου την έννοια, πες μου τα βασικά σημεία ή τι να κρατήσω για διάβασμα..."
          rows={4}
          className="chat-textarea document-chat-textarea"
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              onAsk();
            }
          }}
        />

        <div className="document-chat-actions">
          <button
            type="submit"
            disabled={loading || !question.trim()}
            className="btn btn-primary document-chat-send-btn"
          >
            <SendHorizonal size={16} />
            <span>{loading ? "Αποστολή..." : "Ask AI"}</span>
          </button>

          <button
            type="button"
            className="btn btn-secondary"
            disabled={loading}
            onClick={() => submitQuestion("Φτιάξε μου σύντομες σημειώσεις μελέτης")}
          >
            <BookOpenCheck size={16} />
            <span>Study notes</span>
          </button>
        </div>
      </form>
    </section>
  );
}