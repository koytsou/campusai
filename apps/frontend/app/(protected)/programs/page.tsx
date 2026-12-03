"use client";

import Link from "next/link";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/src/lib/api/client";
import { getMe } from "@/src/lib/api/endpoints";
import { GraduationCap, ArrowUpRight, Sparkles, BookOpen } from "lucide-react";

type ProgramOut = {
  id: number;
  code: string;
  title: string;
  ects_required: number;
};

export default function ProgramsPage() {
  const router = useRouter();

  const meQ = useQuery({
    queryKey: ["me"],
    queryFn: getMe,
  });

  const programsQ = useQuery({
    queryKey: ["programs"],
    queryFn: () => apiFetch<ProgramOut[]>("/programs"),
    enabled: meQ.data?.role === "admin",
  });

  useEffect(() => {
    if (!meQ.data) return;

    if (meQ.data.role === "student" && meQ.data.program_id) {
      router.replace(`/programs/${meQ.data.program_id}`);
    }
  }, [meQ.data, router]);

  if (meQ.isLoading) {
    return <div style={{ padding: 24 }}>Loading...</div>;
  }

  if (meQ.isError || !meQ.data) {
    return <div style={{ padding: 24 }}>Failed to load user profile.</div>;
  }

  if (meQ.data.role === "student" && !meQ.data.program_id) {
    return (
      <div className="programs-page">
        <section className="programs-hero">
          <div className="programs-hero-icon">
            <GraduationCap size={22} />
          </div>

          <div>
            <h1 className="programs-title">Programs</h1>
            <p className="programs-subtitle">
              Το πανεπιστημιακό σου πρόγραμμα θα εμφανιστεί εδώ μόλις συνδεθεί στον λογαριασμό σου.
            </p>
          </div>
        </section>

        <section className="ui-card">
          <div className="programs-empty">
            <div className="programs-empty-icon">
              <BookOpen size={20} />
            </div>
            <div className="programs-empty-title">Δεν έχει συνδεθεί πρόγραμμα</div>
            <div className="programs-empty-text">
              Επικοινώνησε με τον διαχειριστή ώστε να αντιστοιχιστεί πρόγραμμα σπουδών στον λογαριασμό σου.
            </div>
          </div>
        </section>
      </div>
    );
  }

  if (meQ.data.role === "student") {
    return <div style={{ padding: 24 }}>Redirecting to your program...</div>;
  }

  if (programsQ.isLoading) {
    return <div style={{ padding: 24 }}>Loading programs...</div>;
  }

  if (programsQ.isError) {
    return (
      <div className="programs-page">
        <section className="programs-hero">
          <div className="programs-hero-icon">
            <GraduationCap size={22} />
          </div>

          <div>
            <h1 className="programs-title">Programs</h1>
            <p className="programs-subtitle">
              Περιήγηση στα διαθέσιμα προγράμματα σπουδών.
            </p>
          </div>
        </section>

        <section className="ui-card">
          <div className="course-inline-error">
            Failed to load programs.{" "}
            {programsQ.error instanceof Error ? programsQ.error.message : ""}
          </div>
        </section>
      </div>
    );
  }

  const programs = programsQ.data ?? [];

  return (
    <div className="programs-page">
      <section className="programs-hero">
        <div className="programs-hero-icon">
          <GraduationCap size={22} />
        </div>

        <div>
          <h1 className="programs-title">Programs</h1>
          <p className="programs-subtitle">
            Δες όλα τα διαθέσιμα προγράμματα σπουδών και μπες στο αναλυτικό academic dashboard του καθενός.
          </p>
        </div>
      </section>

      <section className="ui-card">
        <div className="programs-head">
          <div>
            <h2 className="ui-section-title">Available Programs</h2>
            <div className="ui-muted">{programs.length} programs</div>
          </div>
        </div>

        {programs.length === 0 ? (
          <div className="programs-empty">
            <div className="programs-empty-icon">
              <Sparkles size={20} />
            </div>
            <div className="programs-empty-title">No programs found</div>
            <div className="programs-empty-text">
              Δεν βρέθηκαν διαθέσιμα προγράμματα αυτή τη στιγμή.
            </div>
          </div>
        ) : (
          <div className="programs-grid">
            {programs.map((p) => (
              <article key={p.id} className="program-card">
                <div className="program-card-top">
                  <div className="program-card-icon">
                    <BookOpen size={18} />
                  </div>

                  <div className="program-card-badges">
                    <span className="ui-badge">{p.code}</span>
                    <span className="ui-badge">{p.ects_required} ECTS</span>
                  </div>
                </div>

                <div className="program-card-body">
                  <div className="program-card-title">{p.title}</div>
                  <div className="program-card-subtitle">
                    Program ID #{p.id}
                  </div>
                </div>

                <div className="program-card-actions">
                  <Link
                    href={`/programs/${p.id}`}
                    className="btn btn-secondary program-link-btn"
                  >
                    <ArrowUpRight size={16} />
                    <span>View Program</span>
                  </Link>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}