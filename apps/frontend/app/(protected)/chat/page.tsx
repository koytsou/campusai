"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  askChat,
  ChatAskOut,
  ChatHistoryOut,
  clearChatHistory,
  getChatHistory,
  getMe,
} from "@/src/lib/api/endpoints";
import { useAuthStore } from "@/src/lib/auth/store";
import { Bot, SendHorizonal, Trash2, Sparkles } from "lucide-react";
import ChatMarkdown from "@/src/components/chat/ChatMarkdown";

type Msg = {
  id: string;
  role: "user" | "assistant";
  text: string;
  kind: "normal" | "typing";
};

type ChatMode = "auto";

const uid = () => `${Date.now()}-${Math.random().toString(16).slice(2)}`;

export default function ChatPage() {
  const router = useRouter();
  const me = useAuthStore((s) => s.me);
  const isAdmin = me?.role === "admin";

  const DEBUG = process.env.NEXT_PUBLIC_CHAT_DEBUG === "1";

  const [toast, setToast] = useState<{ type: "success" | "error"; text: string } | null>(null);
  function showToast(type: "success" | "error", text: string) {
    setToast({ type, text });
    window.setTimeout(() => setToast(null), 2500);
  }

  const [question, setQuestion] = useState("");
  const [courseId, setCourseId] = useState<string>("");

  const mode: ChatMode = "auto";
  const [optimistic, setOptimistic] = useState<Msg[]>([]);

  const meQ = useQuery({
    queryKey: ["me"],
    queryFn: () => getMe(),
    staleTime: 60_000,
    enabled: !isAdmin,
  });

  const programId = useMemo(() => {
    const pid = meQ.data?.program_id;
    return pid ? String(pid) : "";
  }, [meQ.data?.program_id]);

  const historyQ = useQuery<ChatHistoryOut>({
    queryKey: ["chat-history"],
    queryFn: () => getChatHistory(undefined, 500),
    staleTime: 10_000,
    enabled: !isAdmin,
  });

  const serverHistory = useMemo<Msg[]>(() => {
    const items = historyQ.data?.items ?? [];
    return items.map(
      (x): Msg => ({
        id: uid(),
        role: x.role as Msg["role"],
        text: x.content,
        kind: "normal",
      })
    );
  }, [historyQ.data]);

  const history = useMemo<Msg[]>(() => {
    return [...serverHistory, ...optimistic];
  }, [serverHistory, optimistic]);

  const bottomRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [history.length]);

  const [dotCount, setDotCount] = useState(1);
  useEffect(() => {
    if (!history.some((m) => m.kind === "typing")) return;

    const interval = window.setInterval(() => {
      setDotCount((prev) => (prev % 3) + 1);
    }, 400);

    return () => window.clearInterval(interval);
  }, [history]);

  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const didAutoClearRef = useRef(false);

  useEffect(() => {
    if (isAdmin) {
      router.replace("/admin");
    }
  }, [isAdmin, router]);

  useEffect(() => {
    async function autoClearOnEnter() {
      if (isAdmin) return;
      if (didAutoClearRef.current) return;
      didAutoClearRef.current = true;

      try {
        await clearChatHistory();
        setOptimistic([]);
        await historyQ.refetch();
      } catch (e) {
        console.error("Failed to auto-clear chat history", e);
      }
    }

    autoClearOnEnter();
  }, [historyQ, isAdmin]);

  const askM = useMutation({
    mutationFn: async (q: string) => {
      const courseIdNum = courseId.trim() ? Number(courseId) : null;
      const safeCourseId = Number.isFinite(courseIdNum as number) ? courseIdNum : null;

      const basePayload = {
        question: q,
        top_k: 5,
        program_id: programId ? Number(programId) : null,
        course_id: safeCourseId,
        include_progress: true,
      };

      return await askChat({ ...basePayload, mode });
    },

    onSuccess: async (data: ChatAskOut) => {
      setOptimistic((prev) => {
        const next: Msg[] = [...prev];
        for (let i = next.length - 1; i >= 0; i--) {
          if (next[i].role === "assistant" && next[i].text === "CampusAI γράφει…") {
            next[i] = { ...next[i], text: data.answer, kind: "normal" as const };
            return next;
          }
        }
        return [...next, { id: uid(), role: "assistant", text: data.answer, kind: "normal" }];
      });

      await historyQ.refetch();
      setOptimistic([]);

      setQuestion("");
      inputRef.current?.focus();
      setDotCount(1);
    },

    onError: (err) => {
      setOptimistic((prev) => prev.filter((m) => m.text !== "CampusAI γράφει…"));
      showToast("error", err instanceof Error ? err.message : "unknown error");
      inputRef.current?.focus();
      setDotCount(1);
    },
  });

  const subtitle = "Auto: facts-first (campus) + helpful όταν χρειάζεται (advisor/general fallback).";

  function submit(qRaw: string) {
    const q = qRaw.trim();

    if (!q || askM.isPending || isAdmin) return;

    setOptimistic((prev) => [
      ...prev,
      { id: uid(), role: "user", text: q, kind: "normal" },
      { id: uid(), role: "assistant", text: "CampusAI γράφει…", kind: "typing" },
    ]);

    askM.mutate(q);
    setQuestion("");
  }

  if (isAdmin) {
    return null;
  }

  return (
    <div className="chat-page">
      <div className="chat-hero ui-card-soft">
        <div className="chat-hero-icon">
          <Bot size={22} />
        </div>

        <div>
          <h1 className="chat-title">CampusAI Chat</h1>
          <p className="chat-subtitle">
            Ρώτησε για μαθήματα, προαπαιτούμενα, προτάσεις μαθημάτων, πρόοδο ή career guidance.
          </p>
        </div>
      </div>

      {toast && (
        <div className={`chat-toast ${toast.type === "success" ? "success" : "error"}`}>
          <div className="chat-toast-title">
            {toast.type === "success" ? "✅ Επιτυχία" : "❌ Σφάλμα"}
          </div>
          <div>{toast.text}</div>
        </div>
      )}

      <section className="chat-main ui-card">
        <div className="chat-toolbar">
          <div className="chat-toolbar-left">
            <div className="chat-toolbar-badge">
              <Sparkles size={16} />
              <span>AI Study Assistant</span>
            </div>
            <div className="chat-toolbar-text">{subtitle}</div>
          </div>

          <button
            type="button"
            onClick={async () => {
              try {
                await clearChatHistory();
                setOptimistic([]);
                await historyQ.refetch();
                showToast("success", "Καθαρίστηκε το ιστορικό.");
              } catch (e) {
                showToast("error", e instanceof Error ? e.message : "Failed to clear history");
              }
            }}
            className="btn btn-secondary chat-clear-btn"
          >
            <Trash2 size={16} />
            <span>Καθαρισμός</span>
          </button>
        </div>

        {DEBUG && (
          <div className="chat-debug">
            <label className="chat-debug-field">
              <span>program_id (server)</span>
              <input value={programId} readOnly />
            </label>

            <label className="chat-debug-field">
              <span>course_id (optional)</span>
              <input
                value={courseId}
                onChange={(e) => setCourseId(e.target.value)}
                placeholder="π.χ. 2"
              />
            </label>
          </div>
        )}

        <div className="chat-messages">
          {historyQ.isLoading && history.length === 0 && (
            <div className="chat-empty-state">Φορτώνω ιστορικό…</div>
          )}

          {!historyQ.isLoading && history.length === 0 && (
            <div className="chat-empty-state">
              <div className="chat-empty-icon">
                <Bot size={28} />
              </div>
              <div className="chat-empty-title">Ξεκίνα μια συζήτηση με το CampusAI</div>
              <div className="chat-empty-text">
                Π.χ. «Ποια μαθήματα μπορώ να πάρω στο επόμενο εξάμηνο;»
              </div>
            </div>
          )}

          {history.map((m) => (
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
                className={`chat-bubble ${m.role === "user" ? "user" : "assistant"} ${
                  m.kind === "typing" ? "typing" : ""
                }`}
              >
                <div className="chat-bubble-label">
                  {m.role === "user" ? "Εσύ" : "CampusAI"}
                </div>

                <div className="chat-bubble-text">
                  {m.kind === "typing" ? (
                    `CampusAI γράφει${".".repeat(dotCount)}`
                  ) : m.role === "assistant" ? (
                    <ChatMarkdown content={m.text} />
                  ) : (
                    <div className="chat-user-text">{m.text}</div>
                  )}
                </div>
              </div>

              {m.role === "user" && <div className="chat-avatar user">U</div>}
            </div>
          ))}

          <div ref={bottomRef} />
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            submit(question);
          }}
          className="chat-composer"
        >
          <textarea
            ref={inputRef}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submit(question);
              }
            }}
            placeholder='Π.χ. "Μπορώ να δηλώσω CS201;" ή "Πρότεινέ μου μάθημα για backend"'
            rows={3}
            className="chat-textarea"
          />

          <button
            type="submit"
            disabled={!question.trim() || askM.isPending}
            className="btn btn-primary chat-send-btn"
          >
            <SendHorizonal size={16} />
            <span>{askM.isPending ? "Αποστολή..." : "Αποστολή"}</span>
          </button>
        </form>
      </section>

      <style jsx>{`
        @keyframes fadeIn {
          from {
            opacity: 0;
            transform: translateY(6px);
          }
          to {
            opacity: 1;
            transform: translateY(0);
          }
        }
      `}</style>
    </div>
  );
}