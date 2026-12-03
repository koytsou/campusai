"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useAuthStore } from "@/src/lib/auth/store";
import { apiFetch, apiFetchBlob } from "@/src/lib/api/client";
import {
  FileText,
  ArrowLeft,
  Eye,
  Trash2,
  FileSearch,
  Files,
} from "lucide-react";

type AdminMaterialOut = {
  id: number;
  title: string;
  course_id: number;
  mime_type?: string | null;
  source_kind?: string | null;
  original_filename?: string | null;
  file_path?: string | null;
  size_bytes?: number | null;
  created_at: string;
};

export default function AdminCourseMaterialsPage() {
  const router = useRouter();
  const params = useParams<{ programId: string; courseId: string }>();
  const programId = Number(params.programId);
  const courseId = Number(params.courseId);

  const me = useAuthStore((s) => s.me);
  const isAdmin = useMemo(() => me?.role === "admin", [me]);

  const [loading, setLoading] = useState(true);
  const [items, setItems] = useState<AdminMaterialOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  useEffect(() => {
    if (!me) return;
    if (!isAdmin) {
      router.replace("/dashboard");
      return;
    }

    (async () => {
      try {
        setError(null);
        const res = await apiFetch<AdminMaterialOut[]>(
          `/admin/courses/${courseId}/materials`
        );
        setItems(res);
      } catch (e: unknown) {
        setError(e instanceof Error ? e.message : "Failed to load materials");
      } finally {
        setLoading(false);
      }
    })();
  }, [me, isAdmin, router, courseId]);

  const formatBytes = (bytes?: number | null) => {
    if (!bytes || bytes <= 0) return "-";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  async function openFile(docId: number) {
    try {
      const blob = await apiFetchBlob(`/admin/materials/${docId}/file`);
      const blobUrl = URL.createObjectURL(blob);
      window.open(blobUrl, "_blank", "noopener,noreferrer");
    } catch (e) {
      console.error("Open file error:", e);
      alert("Αποτυχία ανοίγματος αρχείου.");
    }
  }

  async function onDelete(docId: number) {
    if (!confirm("Να διαγραφεί αυτό το material;")) return;

    try {
      setBusyId(docId);
      await apiFetch(`/admin/materials/${docId}`, { method: "DELETE" });
      setItems((prev) => prev.filter((x) => x.id !== docId));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to delete material");
    } finally {
      setBusyId(null);
    }
  }

  if (!me) return null;
  if (!isAdmin) return null;
  if (loading) return <div style={{ padding: 24 }}>Φόρτωση materials...</div>;

  return (
  <div className="admin-page">
    <section className="admin-hero">
      <div className="admin-hero-icon">
        <FileText size={24} />
      </div>

      <div>
        <h1 className="admin-title">Course Materials</h1>
        <p className="admin-subtitle">
          Διαχείριση αρχείων και εκπαιδευτικού υλικού για το course #{courseId}.
        </p>
      </div>
    </section>

    <div className="admin-actions-row">
      <Link
        href={`/admin/programs/${programId}/courses`}
        className="btn btn-secondary admin-link-btn"
      >
        <ArrowLeft size={16} />
        <span>Back to Courses</span>
      </Link>
    </div>

    {error && <div className="admin-error-banner">{error}</div>}

    <section className="ui-card">
      <div className="admin-section-head">
        <h2 className="ui-section-title">Uploaded materials</h2>
        <div className="ui-muted">{items.length} items</div>
      </div>

      <div className="admin-card-list">
        {items.map((m) => (
          <div key={m.id} className="admin-item-card">
            <div className="admin-item-main">
              <div className="admin-item-header">
                <div>
                  <div className="admin-item-title">{m.title}</div>
                  <div className="admin-item-subtitle">Material ID {m.id}</div>
                </div>

                <div className="admin-user-badges">
                  <span className="ui-badge">
                    <Files size={14} />
                    {m.mime_type || m.source_kind || "-"}
                  </span>

                  <span className="ui-badge">
                    <FileSearch size={14} />
                    {formatBytes(m.size_bytes)}
                  </span>
                </div>
              </div>

              <div className="admin-meta-grid">
                <div className="admin-meta-item">
                  <span className="admin-meta-label">Filename</span>
                  <span className="admin-meta-value">
                    {m.original_filename || "-"}
                  </span>
                </div>

                <div className="admin-meta-item">
                  <span className="admin-meta-label">Created</span>
                  <span className="admin-meta-value">
                    {new Date(m.created_at).toLocaleString("el-GR")}
                  </span>
                </div>
              </div>
            </div>

            <div className="admin-item-actions">
              <button
                onClick={() => router.push(`/documents/${m.id}`)}
                className="btn btn-secondary"
              >
                <Eye size={16} />
                <span>View</span>
              </button>

              {(m.mime_type?.includes("pdf") ||
                m.original_filename?.toLowerCase().endsWith(".pdf")) && (
                <button
                  onClick={() => openFile(m.id)}
                  className="btn btn-secondary"
                >
                  <FileText size={16} />
                  <span>Open PDF</span>
                </button>
              )}

              <button
                disabled={busyId === m.id}
                onClick={() => onDelete(m.id)}
                className="btn btn-secondary"
              >
                <Trash2 size={16} />
                <span>Delete</span>
              </button>
            </div>
          </div>
        ))}

        {items.length === 0 && (
          <div className="admin-empty-state">
            Δεν υπάρχουν materials ακόμη.
          </div>
        )}
      </div>
    </section>
  </div>
);
}