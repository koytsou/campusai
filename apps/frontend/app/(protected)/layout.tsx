"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useRouter, usePathname } from "next/navigation";

import { getToken, clearToken } from "@/src/lib/auth/token";
import { getMe } from "@/src/lib/api/endpoints";
import { useAuthStore } from "@/src/lib/auth/store";
import {
  LayoutDashboard,
  GraduationCap,
  Bot,
  ClipboardList,
  Rocket,
  Shield,
} from "lucide-react";

type NavItem = {
  href: string;
  label: string;
  icon: React.ElementType;
};

export default function ProtectedLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();

  const me = useAuthStore((s) => s.me);
  const setMe = useAuthStore((s) => s.setMe);

  const [loading, setLoading] = useState(true);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    async function init() {
      const token = getToken();
      if (!token) {
        router.replace("/login");
        return;
      }

      try {
        const user = await getMe();
        setMe(user);
      } catch {
        clearToken();
        setMe(null);
        router.replace("/login");
        return;
      } finally {
        setLoading(false);
      }
    }

    init();
  }, [router, setMe]);

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!me) return;

    const adminBlockedPaths = ["/dashboard", "/chat", "/attempts", "/career"];

    if (me.role === "admin") {
      if (pathname === "/dashboard") {
        router.replace("/admin");
        return;
      }

      if (adminBlockedPaths.includes(pathname)) {
        router.replace("/admin");
        return;
      }
    }
  }, [me, pathname, router]);

  function logout() {
    clearToken();
    setMe(null);
    router.replace("/login");
  }

  const nav = useMemo<NavItem[]>(() => {
    if (me?.role === "admin") {
      return [
        { href: "/admin", label: "Dashboard", icon: Shield },
        { href: "/programs", label: "Programs", icon: GraduationCap },
      ];
    }

    return [
      { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { href: "/programs", label: "Programs", icon: GraduationCap },
      { href: "/chat", label: "AI Chat", icon: Bot },
      { href: "/attempts", label: "Attempts", icon: ClipboardList },
      { href: "/career", label: "Career", icon: Rocket },
    ];
  }, [me?.role]);

  function isActive(href: string) {
    return pathname === href || pathname.startsWith(`${href}/`);
  }

  if (loading) {
    return (
      <div className="app-loading-screen">
        <div className="app-loading-card">
          <div className="app-loading-logo">CampusAI</div>
          <div className="app-loading-text">Φόρτωση περιβάλλοντος...</div>
        </div>
      </div>
    );
  }

  if (!me) return null;

  return (
    <div className="app-shell">
      {mobileMenuOpen && (
        <button
          className="app-overlay"
          aria-label="Close menu"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}

      <aside className={`app-sidebar ${mobileMenuOpen ? "open" : ""}`}>
        <div className="brand-block">
          <div className="brand-badge">AI</div>
          <div>
            <h1 className="brand-title">CampusAI</h1>
            <p className="brand-subtitle">
              {me.role === "admin"
                ? "Administration panel"
                : "Student success platform"}
            </p>
          </div>
        </div>

        <div className="user-panel">
          <div className="user-avatar">
            {(me.email?.[0] ?? "U").toUpperCase()}
          </div>
          <div className="user-meta">
            <div className="user-email">{me.email ?? "-"}</div>
            <div className="user-role">
              {me.role === "admin" ? "Administrator" : "Student"}
            </div>
            {me.role !== "admin" && me.program_title ? (
              <div className="user-program">{me.program_title}</div>
            ) : null}
          </div>
        </div>

        <nav className="nav-list">
          {nav.map((item) => {
            const Icon = item.icon;
            const active = isActive(item.href);

            return (
              <Link
                key={item.href}
                href={item.href}
                className={`nav-link ${active ? "active" : ""}`}
              >
                <Icon size={18} className="nav-icon" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <button onClick={logout} className="btn btn-secondary btn-full">
            Logout
          </button>
        </div>
      </aside>

      <div className="app-main-wrap">
        <header className="app-topbar">
          <div className="topbar-left">
            <button
              className="mobile-menu-btn"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open menu"
            >
              ☰
            </button>

            <div>
              <div className="topbar-title">CampusAI</div>
              <div className="topbar-subtitle">
                {me.role === "admin"
                  ? "Administration and system management"
                  : "Personalized academic guidance"}
              </div>
            </div>
          </div>

          <div className="topbar-right">
            <div className="topbar-pill">
              <span className="status-dot" />
              {me.role === "admin" ? "Admin access" : "Student access"}
            </div>
          </div>
        </header>

        <main className="app-main">
          <div className="page-container">{children}</div>
        </main>
      </div>
    </div>
  );
}