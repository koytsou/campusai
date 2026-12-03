"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { apiFetch, apiFetchBlob } from "@/src/lib/api/client";
import DocumentChatBox from "@/src/components/chat/DocumentChatBox";
import {
  FileText,
  BookOpen,
  ArrowLeft,
  Sparkles,
  FileSearch,
  CalendarDays,
  BadgeInfo,
  ExternalLink,
  Presentation,
} from "lucide-react";

type DocumentOut = {
  id: number;
  title: string;
  content: string;
  created_at: string;
  course_id?: number | null;
  extracted_text?: string | null;
  mime_type?: string | null;
  source_type?: string | null;
  doc_type?: string | null;
  is_syllabus?: boolean;
  original_filename?: string | null;
  size_bytes?: number | null;
};

type CourseOut = {
  id: number;
  program_id: number;
  code: string;
  title: string;
  description?: string | null;
  semester: number;
  ects: number;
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

export default function DocumentPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const docId = Number(params.id);

  const [pdfUrl, setPdfUrl] = useState<string | null>(null);

  const docQ = useQuery({
    queryKey: ["document", docId],
    queryFn: () => apiFetch<DocumentOut>(`/documents/${docId}`),
    enabled: Number.isFinite(docId) && docId > 0,
  });

  const courseId = docQ.data?.course_id ?? null;

  const courseQ = useQuery({
    queryKey: ["course-from-document", courseId],
    queryFn: () => apiFetch<CourseOut>(`/courses/${courseId}`),
    enabled: !!courseId,
  });

  useEffect(() => {
    let cancelled = false;
    let activeUrl: string | null = null;

    const loadPdf = async () => {
      const isPdf =
        docQ.data?.mime_type?.includes("pdf") ||
        docQ.data?.original_filename?.toLowerCase().endsWith(".pdf");

      if (!isPdf || !docQ.data) {
        if (!cancelled) {
          setPdfUrl((prev) => {
            if (prev) URL.revokeObjectURL(prev);
            return null;
          });
        }
        return;
      }

      try {
        const blob = await apiFetchBlob(`/documents/${docId}/file`);
        activeUrl = URL.createObjectURL(blob);

        if (!cancelled) {
          setPdfUrl((prev) => {
            if (prev) URL.revokeObjectURL(prev);
            return activeUrl;
          });
        }
      } catch (err) {
        console.error("PDF preview failed", err);

        if (!cancelled) {
          setPdfUrl((prev) => {
            if (prev) URL.revokeObjectURL(prev);
            return null;
          });
        }
      }
    };

    loadPdf();

    return () => {
      cancelled = true;
      if (activeUrl) URL.revokeObjectURL(activeUrl);
    };
  }, [docId, docQ.data]);

  const openOriginalFile = async () => {
    try {
      const blob = await apiFetchBlob(`/documents/${docId}/file`);
      const blobUrl = URL.createObjectURL(blob);
      window.open(blobUrl, "_blank", "noopener,noreferrer");
    } catch (err) {
      console.error(err);
      alert("Αποτυχία ανοίγματος αρχείου.");
    }
  };

  const previewText =
    docQ.data?.extracted_text?.trim() ||
    docQ.data?.content?.trim() ||
    "Δεν υπάρχει διαθέσιμο κείμενο προεπισκόπησης.";

  if (docQ.isLoading) {
    return <div style={{ padding: 24 }}>Loading document…</div>;
  }

  if (docQ.isError || !docQ.data) {
    return <div style={{ padding: 24 }}>Failed to load document.</div>;
  }

  const doc = docQ.data;

  const isPdf =
    doc.mime_type?.includes("pdf") ||
    doc.original_filename?.toLowerCase().endsWith(".pdf");

  const isPptx =
    doc.mime_type?.includes("presentation") ||
    doc.original_filename?.toLowerCase().endsWith(".pptx");

  return (
    <div className="document-page">
      <section className="document-hero">
        <div className="document-hero-main">
          <div className="document-hero-badge">
            <FileText size={16} />
            <span>Document Reader</span>
          </div>

          <h1 className="document-title">{doc.title}</h1>

          <div className="document-badges">
            {doc.is_syllabus ? (
              <span className="ui-badge ui-badge-success">Syllabus</span>
            ) : null}

            <span className="ui-badge">
              <BadgeInfo size={14} />
              {doc.doc_type || "Document"}
            </span>

            <span className="ui-badge">
              <FileSearch size={14} />
              {formatMime(doc.mime_type)}
            </span>

            <span className="ui-badge">{formatBytes(doc.size_bytes)}</span>
          </div>

          <div className="document-submeta">
            {doc.original_filename
              ? `Αρχείο: ${doc.original_filename}`
              : "Χωρίς όνομα αρχείου"}
          </div>

          {courseQ.data ? (
            <div className="document-course-link">
              Μάθημα:{" "}
              <Link href={`/courses/${courseQ.data.id}`}>
                <strong>{courseQ.data.code}</strong> — {courseQ.data.title}
              </Link>
            </div>
          ) : doc.course_id ? (
            <div className="document-submeta">Μάθημα ID: {doc.course_id}</div>
          ) : null}
        </div>

        <div className="document-hero-actions">
          {(isPdf || isPptx) && (
            <button className="btn btn-secondary" onClick={openOriginalFile}>
              <ExternalLink size={16} />
              <span>{isPptx ? "Open presentation" : "Open file"}</span>
            </button>
          )}

          {doc.course_id ? (
            <button
              className="btn btn-secondary"
              onClick={() =>
                router.push(`/chat?courseId=${doc.course_id}&docId=${doc.id}`)
              }
            >
              <Sparkles size={16} />
              <span>Ask AI</span>
            </button>
          ) : (
            <button
              className="btn btn-secondary"
              onClick={() => router.push(`/chat?docId=${doc.id}`)}
            >
              <Sparkles size={16} />
              <span>Ask AI</span>
            </button>
          )}

          {doc.course_id ? (
            <Link
              href={`/courses/${doc.course_id}/materials`}
              className="btn btn-secondary document-link-btn"
            >
              <ArrowLeft size={16} />
              <span>Back to materials</span>
            </Link>
          ) : null}

          {doc.course_id ? (
            <Link
              href={`/courses/${doc.course_id}`}
              className="btn btn-secondary document-link-btn"
            >
              <BookOpen size={16} />
              <span>Back to course</span>
            </Link>
          ) : null}
        </div>
      </section>

      <div className="document-info-grid">
        <section className="ui-card">
          <h2 className="ui-section-title">Document Info</h2>

          <div className="document-meta-grid">
            <div className="document-meta-card">
              <span className="document-meta-label">ID</span>
              <span className="document-meta-value">{doc.id}</span>
            </div>

            <div className="document-meta-card">
              <span className="document-meta-label">Created</span>
              <span className="document-meta-value">
                <CalendarDays size={14} />
                {new Date(doc.created_at).toLocaleString("el-GR")}
              </span>
            </div>

            <div className="document-meta-card">
              <span className="document-meta-label">Type</span>
              <span className="document-meta-value">{doc.doc_type || "-"}</span>
            </div>

            <div className="document-meta-card">
              <span className="document-meta-label">MIME</span>
              <span className="document-meta-value">
                {formatMime(doc.mime_type)}
              </span>
            </div>

            <div className="document-meta-card">
              <span className="document-meta-label">Source</span>
              <span className="document-meta-value">
                {doc.source_type || "-"}
              </span>
            </div>

            <div className="document-meta-card">
              <span className="document-meta-label">Syllabus</span>
              <span className="document-meta-value">
                {doc.is_syllabus ? "Ναι" : "Όχι"}
              </span>
            </div>
          </div>
        </section>

        <section className="ui-card">
          <div className="document-section-head">
            <h2 className="ui-section-title">
              {isPdf ? "PDF Preview" : isPptx ? "Presentation File" : "Preview"}
            </h2>

            {(isPdf || isPptx) && (
              <button className="btn btn-secondary" onClick={openOriginalFile}>
                <ExternalLink size={16} />
                <span>{isPptx ? "Open presentation" : "Open file"}</span>
              </button>
            )}
          </div>

          {isPdf && pdfUrl ? (
            <iframe
              src={pdfUrl}
              className="document-pdf-frame"
              title="PDF Preview"
            />
          ) : isPptx ? (
            <div className="document-file-preview-placeholder">
              <div className="document-file-preview-header">
                <div className="document-file-preview-icon">
                  <Presentation size={18} />
                </div>
                <div>
                  <div className="document-file-preview-title">
                    PowerPoint Presentation
                  </div>
                  <div className="document-file-preview-text">
                    Το αρχείο είναι σε μορφή PPTX και ανοίγει εξωτερικά με τον
                    κατάλληλο viewer. Το AI μπορεί να αξιοποιήσει το εξαγόμενο
                    κείμενο για σύνοψη και ερωτήσεις.
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div className="document-preview-box">{previewText}</div>
          )}
        </section>
      </div>

      {!isPdf && !isPptx && (
        <section className="ui-card">
          <h2 className="ui-section-title">Extracted Text Preview</h2>
          <div className="document-preview-box">{previewText}</div>
        </section>
      )}

      <DocumentChatBox docId={doc.id} />
    </div>
  );
}