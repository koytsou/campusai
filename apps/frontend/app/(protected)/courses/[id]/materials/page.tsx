"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";

import { apiFetch } from "@/src/lib/api/client";
import {
  FileText,
  ArrowLeft,
  Files,
  ArrowUpRight,
  BadgeInfo,
  Sparkles,
  BookOpenCheck,
  BookText,
} from "lucide-react";

type DocumentOut = {
  id: number;
  title: string;
  mime_type?: string | null;
  doc_type?: string | null;
  is_syllabus?: boolean;
  original_filename?: string | null;
  size_bytes?: number | null;
  created_at?: string;
};

type AITextOut = {
  text: string;
};

function formatBytes(bytes?: number | null) {
  if (!bytes || bytes <= 0) return "-";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatMime(mime?: string | null) {
  if (!mime) return "-";
  if (mime.includes("pdf")) return "PDF";
  if (mime.includes("presentation")) return "PPTX";
  if (mime.includes("powerpoint")) return "PPT";
  if (mime.includes("word")) return "DOCX";
  if (mime.includes("text")) return "TXT";
  if (mime.includes("json")) return "JSON";
  return mime.split("/")[1] ?? mime;
}

export default function CourseMaterialsPage() {
  const params = useParams<{ id: string }>();
  const courseId = Number(params.id);

  const docsQ = useQuery({
    queryKey: ["course-documents", courseId],
    queryFn: () => apiFetch<DocumentOut[]>(`/documents/by-course/${courseId}`),
    enabled: Number.isFinite(courseId) && courseId > 0,
  });

  const summaryM = useMutation({
    mutationFn: () =>
      apiFetch<AITextOut>(`/documents/course/${courseId}/summary`, {
        method: "POST",
      }),
  });

  const guideM = useMutation({
    mutationFn: () =>
      apiFetch<AITextOut>(`/documents/course/${courseId}/study-guide`, {
        method: "POST",
      }),
  });

  if (docsQ.isLoading) {
    return <div style={{ padding: 24 }}>Loading materials...</div>;
  }

  if (docsQ.isError) {
    return <div style={{ padding: 24 }}>Failed to load materials.</div>;
  }

  const docs = docsQ.data ?? [];
  const aiText = guideM.data?.text || summaryM.data?.text || null;
  const aiLoading = summaryM.isPending || guideM.isPending;
  const aiError = summaryM.isError || guideM.isError;

  return (
    <div className="course-materials-page">
      <section className="course-materials-hero">
        <div className="course-materials-hero-icon">
          <Files size={22} />
        </div>

        <div>
          <h1 className="course-materials-title">Course Materials</h1>
          <p className="course-materials-subtitle">
            Όλο το διαθέσιμο υλικό του μαθήματος σε ένα σημείο.
          </p>
        </div>
      </section>

      <div className="course-materials-topbar">
        <div className="ui-muted">{docs.length} documents</div>

        <Link
          href={`/courses/${courseId}`}
          className="btn btn-secondary course-link-btn"
        >
          <ArrowLeft size={16} />
          <span>Back to course</span>
        </Link>
      </div>

      <section className="ui-card">
        <div className="course-materials-ai-head">
          <div>
            <h2 className="ui-section-title">AI Study Tools</h2>
            <div className="ui-muted">
              Δημιούργησε σύνοψη ή οδηγό μελέτης για όλο το υλικό του μαθήματος.
            </div>
          </div>

          <div className="course-materials-ai-actions">
            <button
              className="btn btn-primary"
              onClick={() => summaryM.mutate()}
              disabled={aiLoading || docs.length === 0}
            >
              <Sparkles size={16} />
              <span>Summarize Materials</span>
            </button>

            <button
              className="btn btn-secondary"
              onClick={() => guideM.mutate()}
              disabled={aiLoading || docs.length === 0}
            >
              <BookOpenCheck size={16} />
              <span>Generate Study Guide</span>
            </button>
          </div>
        </div>

        {docs.length === 0 && (
          <div className="course-materials-ai-empty">
            Δεν υπάρχουν ακόμη αρκετά materials για AI σύνοψη.
          </div>
        )}

        {aiLoading && (
          <div className="ui-muted">Το AI επεξεργάζεται το υλικό…</div>
        )}

        {aiError && (
          <div className="course-inline-error">
            Αποτυχία δημιουργίας AI αποτελέσματος.
          </div>
        )}

        {aiText && (
          <div className="course-materials-ai-result">
            <div className="course-materials-ai-result-title">
              <BookText size={16} />
              <span>
                {guideM.data?.text ? "Study Guide" : "Summary"}
              </span>
            </div>

            <div className="course-materials-ai-result-box">{aiText}</div>
          </div>
        )}
      </section>

      {docs.length === 0 && (
        <section className="ui-card">
          <div className="course-state-block neutral">
            <Files size={18} />
            <div>
              <div className="course-state-title">No materials yet</div>
              <div className="course-state-text">
                Δεν υπάρχουν ακόμη διαθέσιμα materials για αυτό το μάθημα.
              </div>
            </div>
          </div>
        </section>
      )}

      {docs.length > 0 && (
        <div className="course-materials-grid-page">
          {docs.map((doc) => (
            <article key={doc.id} className="course-material-page-card">
              <div className="course-material-page-top">
                <div className="course-material-page-icon">
                  <FileText size={18} />
                </div>

                <div className="course-material-page-badges">
                  {doc.is_syllabus ? (
                    <span className="ui-badge ui-badge-success">Syllabus</span>
                  ) : null}

                  <span className="ui-badge">
                    {doc.doc_type || formatMime(doc.mime_type)}
                  </span>
                </div>
              </div>

              <div className="course-material-page-body">
                <div className="course-material-page-title">{doc.title}</div>

                <div className="course-material-page-subtitle">
                  {doc.original_filename || "Unnamed file"}
                </div>

                <div className="course-material-page-meta">
                  <span className="ui-badge">
                    <BadgeInfo size={14} />
                    {formatMime(doc.mime_type)}
                  </span>

                  <span className="ui-badge">{formatBytes(doc.size_bytes)}</span>
                </div>
              </div>

              <div className="course-material-page-actions">
                <Link
                  href={`/documents/${doc.id}`}
                  className="btn btn-secondary course-link-btn"
                >
                  <ArrowUpRight size={16} />
                  <span>View document</span>
                </Link>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}