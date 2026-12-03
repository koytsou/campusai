"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";

import { useAuthStore } from "@/src/lib/auth/store";
import {
  adminListCourses,
  adminListProgramPrereqs,
  type AdminCourseOut,
  type AdminPrereqPairOut,
} from "@/src/lib/api/endpoints";
import { getErrorMessage } from "@/src/lib/utils/errors";
import {
  Network,
  ArrowLeft,
  BookOpen,
  GitBranch,
  GraduationCap,
} from "lucide-react";

type Pos = { x: number; y: number; w: number; h: number };

export default function AdminProgramGraphPage() {
  const router = useRouter();
  const params = useParams<{ programId: string }>();
  const programId = Number(params.programId);

  const me = useAuthStore((s) => s.me);
  const isAdmin = useMemo(() => me?.role === "admin", [me]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [courses, setCourses] = useState<AdminCourseOut[]>([]);
  const [pairs, setPairs] = useState<AdminPrereqPairOut[]>([]);

  // semester -> courses
  const bySemester = useMemo(() => {
    const m = new Map<number, AdminCourseOut[]>();
    for (const c of courses) {
      m.set(c.semester, [...(m.get(c.semester) ?? []), c]);
    }
    for (const [sem, arr] of m) {
      arr.sort((a, b) => a.code.localeCompare(b.code));
      m.set(sem, arr);
    }
    return [...m.entries()].sort((a, b) => a[0] - b[0]);
  }, [courses]);

  // positions for svg overlay
  const containerRef = useRef<HTMLDivElement | null>(null);
  const cardRefs = useRef<Map<number, HTMLDivElement>>(new Map());
  const [positions, setPositions] = useState<Map<number, Pos>>(new Map());

  useEffect(() => {
    if (!me) return;
    if (!isAdmin) {
      router.replace("/dashboard");
      return;
    }

    (async () => {
      setError(null);
      setLoading(true);
      try {
        const [cs, pr] = await Promise.all([
          adminListCourses(programId),
          adminListProgramPrereqs(programId),
        ]);
        setCourses(cs);
        setPairs(pr);
      } catch (e: unknown) {
        setError(getErrorMessage(e) ?? "Failed to load graph data");
      } finally {
        setLoading(false);
      }
    })();
  }, [me, isAdmin, router, programId]);

  // measure after render + on resize
  useEffect(() => {
    function measure() {
      const root = containerRef.current;
      if (!root) return;

      const rootRect = root.getBoundingClientRect();
      const next = new Map<number, Pos>();

      for (const [id, el] of cardRefs.current.entries()) {
        const r = el.getBoundingClientRect();
        next.set(id, {
          x: r.left - rootRect.left,
          y: r.top - rootRect.top,
          w: r.width,
          h: r.height,
        });
      }

      setPositions(next);
    }

    const t = setTimeout(measure, 0);
    window.addEventListener("resize", measure);

    return () => {
      clearTimeout(t);
      window.removeEventListener("resize", measure);
    };
  }, [courses, bySemester]);

  if (!me) return null;
  if (!isAdmin) return null;
  if (loading) return <div style={{ padding: 24 }}>Φόρτωση graph...</div>;

  // build svg paths: prerequisite -> course
  const lines = pairs
    .map((p) => {
      const fromId = p.prerequisite?.id;
      const toId = p.course?.id;

      if (!fromId || !toId) return null;

      const from = positions.get(fromId);
      const to = positions.get(toId);

      // αν δεν έχουμε μετρήσει ακόμη positions, skip
      if (!from || !to) return null;

      const x1 = from.x + from.w; // right side of prereq
      const y1 = from.y + from.h / 2;

      const x2 = to.x; // left side of course
      const y2 = to.y + to.h / 2;

      const dx = Math.max(40, (x2 - x1) * 0.5);
      const c1x = x1 + dx;
      const c1y = y1;
      const c2x = x2 - dx;
      const c2y = y2;

      return {
        key: `${fromId}-${toId}-${p.id}`,
        d: `M ${x1} ${y1} C ${c1x} ${c1y}, ${c2x} ${c2y}, ${x2} ${y2}`,
      };
    })
    .filter(Boolean) as Array<{ key: string; d: string }>;

  return (
  <div className="admin-page">
    <section className="admin-hero">
      <div className="admin-hero-icon">
        <Network size={24} />
      </div>

      <div>
        <h1 className="admin-title">Curriculum Graph</h1>
        <p className="admin-subtitle">
          Οπτικοποίηση της δομής μαθημάτων και των σχέσεων προαπαιτούμενων για το πρόγραμμα #{programId}.
        </p>
      </div>
    </section>

    <div className="admin-actions-row">
      <Link
        href="/admin/programs"
        className="btn btn-secondary admin-link-btn"
      >
        <ArrowLeft size={16} />
        <span>Programs</span>
      </Link>

      <Link
        href={`/admin/programs/${programId}/courses`}
        className="btn btn-secondary admin-link-btn"
      >
        <BookOpen size={16} />
        <span>Courses</span>
      </Link>

      <Link
        href={`/admin/programs/${programId}/prerequisites`}
        className="btn btn-secondary admin-link-btn"
      >
        <GitBranch size={16} />
        <span>Prerequisites</span>
      </Link>
    </div>

    {error && <div className="admin-error-banner">{error}</div>}

    <section className="ui-card graph-card">
      <div className="admin-section-head">
        <h2 className="ui-section-title">Program graph</h2>
        <div className="ui-muted">
          {courses.length} courses • {pairs.length} prerequisite links
        </div>
      </div>

      <div
        ref={containerRef}
        className="graph-board"
      >
        <svg className="graph-svg">
          <defs>
            <marker
              id="arrow"
              viewBox="0 0 10 10"
              refX="10"
              refY="5"
              markerWidth="7"
              markerHeight="7"
              orient="auto"
            >
              <path d="M 0 0 L 10 5 L 0 10 z" />
            </marker>
          </defs>

          {lines.map((l) => (
            <path
              key={l.key}
              d={l.d}
              fill="none"
              stroke="currentColor"
              strokeOpacity={0.24}
              strokeWidth={2.5}
              markerEnd="url(#arrow)"
            />
          ))}
        </svg>

        <div className="graph-columns">
          {bySemester.map(([sem, list]) => (
            <div key={sem} className="graph-semester-column">
              <div className="graph-semester-head">
                <div className="graph-semester-icon">
                  <GraduationCap size={16} />
                </div>

                <div>
                  <div className="graph-semester-title">Semester {sem}</div>
                  <div className="graph-semester-subtitle">
                    {list.length} course{list.length !== 1 ? "s" : ""}
                  </div>
                </div>
              </div>

              <div className="graph-course-stack">
                {list.map((c) => (
                  <div
                    key={c.id}
                    ref={(el) => {
                      if (el) cardRefs.current.set(c.id, el);
                      else cardRefs.current.delete(c.id);
                    }}
                    className="graph-node-card"
                    title={`#${c.id}`}
                  >
                    <div className="graph-node-code">{c.code}</div>
                    <div className="graph-node-title">{c.title}</div>

                    <div className="graph-node-meta">
                      <span>{c.ects} ECTS</span>
                      <span>ID: {c.id}</span>
                    </div>

                    <div className="graph-node-prereqs">
                      Prereqs: {pairs.filter((p) => p.course?.id === c.id).length}
                    </div>
                  </div>
                ))}

                {list.length === 0 && (
                  <div className="graph-empty-column">No courses</div>
                )}
              </div>
            </div>
          ))}
        </div>

        {courses.length === 0 && (
          <div className="graph-global-empty">
            Δεν υπάρχουν courses στο program.
          </div>
        )}
      </div>
    </section>

    <div className="admin-note">
      Αν δεν βλέπεις γραμμές, κάνε refresh αφού φορτώσουν τα data. Οι συνδέσεις σχεδιάζονται αφού μετρηθούν οι θέσεις των cards.
    </div>
  </div>
);
}