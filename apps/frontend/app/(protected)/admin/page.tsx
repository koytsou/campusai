"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { useAuthStore } from "@/src/lib/auth/store";
import { adminDashboard } from "@/src/lib/api/endpoints";
import { getErrorMessage } from "@/src/lib/utils/errors";
import {
  Shield,
  Users,
  GraduationCap,
  ChevronRight,
} from "lucide-react";

export default function AdminHomePage() {
  const router = useRouter();
  const me = useAuthStore((s) => s.me);

  const [loading, setLoading] = useState(true);
  const [info, setInfo] = useState<{ email: string; role: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function init() {
      // ✅ client-side guard
      if (!me) return;
      if (me.role !== "admin") {
        router.replace("/dashboard");
        return;
      }

      try {
        const res = await adminDashboard();
        setInfo({ email: res.email, role: res.role });
      } catch (e: unknown) {
        setError(getErrorMessage(e) ?? "Failed to load admin dashboard");
      } finally {
        setLoading(false);
      }
    }
    init();
  }, [me, router]);

  if (!me) return null;
  if (me.role !== "admin") return null;

  if (loading) return <div style={{ padding: 24 }}>Φόρτωση Admin...</div>;

  return (
  <div className="admin-page">
    <section className="admin-hero">
      <div className="admin-hero-icon">
        <Shield size={24} />
      </div>

      <div>
        <h1 className="admin-title">Admin Panel</h1>
        <p className="admin-subtitle">
          Κεντρική διαχείριση χρηστών, προγραμμάτων σπουδών και ακαδημαϊκής δομής.
        </p>
      </div>
    </section>

    {error && (
      <div className="admin-error-banner">
        {error}
      </div>
    )}

    <section className="ui-card">
      <h2 className="ui-section-title">Admin info</h2>

      <div className="admin-info-grid">
        <div className="admin-info-card">
          <div className="admin-info-label">Email</div>
          <div className="admin-info-value">{info?.email ?? "-"}</div>
        </div>

        <div className="admin-info-card">
          <div className="admin-info-label">Role</div>
          <div className="admin-info-value">{info?.role ?? "-"}</div>
        </div>
      </div>
    </section>

    <section className="admin-links-grid">
      <Link href="/admin/users" className="admin-link-card">
        <div className="admin-link-top">
          <div className="admin-link-icon">
            <Users size={20} />
          </div>
          <ChevronRight size={18} />
        </div>

        <div className="admin-link-title">Users</div>
        <div className="admin-link-text">
          Διαχείριση χρηστών, ρόλων, sessions και student assignments.
        </div>
      </Link>

      <Link href="/admin/programs" className="admin-link-card">
        <div className="admin-link-top">
          <div className="admin-link-icon">
            <GraduationCap size={20} />
          </div>
          <ChevronRight size={18} />
        </div>

        <div className="admin-link-title">Programs</div>
        <div className="admin-link-text">
          Δημιουργία και επεξεργασία προγραμμάτων, μαθημάτων, prerequisites και graph.
        </div>
      </Link>
    </section>
  </div>
);
}