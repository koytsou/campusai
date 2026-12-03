"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  getCareerRecommendations,
  type CareerRecommendationsOut,
} from "@/src/lib/api/endpoints";
import {
  Briefcase,
  Sparkles,
  TrendingUp,
  Brain,
  BookOpen,
  AlertTriangle,
  CheckCircle2,
} from "lucide-react";
import { formatSkillLabel } from "@/src/lib/utils/format";

function percent(v: number) {
  return `${Math.round((v || 0) * 100)}%`;
}

export default function CareerPage() {
  const careerQ = useQuery({
    queryKey: ["career-recommendations"],
    queryFn: getCareerRecommendations,
  });

  if (careerQ.isLoading) {
    return <div style={{ padding: 24 }}>Loading career recommendations...</div>;
  }

  if (careerQ.isError || !careerQ.data) {
    return <div style={{ padding: 24 }}>Failed to load career recommendations.</div>;
  }

  const data: CareerRecommendationsOut = careerQ.data;

  return (
  <div className="career-page">
    <section className="career-hero">
      <div className="career-hero-icon">
        <Briefcase size={22} />
      </div>

      <div>
        <h1 className="career-title">Career Advisor</h1>
        <p className="career-subtitle">
          Προτεινόμενες κατευθύνσεις καριέρας και μαθήματα με βάση τα skills, τα quiz και την πρόοδό σου.
        </p>
      </div>
    </section>

    <section className="ui-card">
      <div className="career-section-head">
        <h2 className="ui-section-title">
          <Brain size={18} />
          <span>Top Skills</span>
        </h2>
      </div>

      {data.top_skills.length === 0 ? (
        <div className="ui-muted">Δεν υπάρχουν ακόμη αρκετά δεδομένα skills.</div>
      ) : (
        <div className="career-skills-grid">
          {data.top_skills.map((s) => (
            <div key={s.skill} className="career-skill-card">
              <div className="career-skill-top">
                <div className="career-skill-name">
                  {formatSkillLabel(s.skill)}
                </div>
                <div className="career-skill-score">{percent(s.score)}</div>
              </div>

              <div className="career-progress-bar">
                <div
                  className="career-progress-fill"
                  style={{ width: `${Math.round((s.score || 0) * 100)}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </section>

    <section className="ui-card">
      <div className="career-section-head">
        <h2 className="ui-section-title">
          <Sparkles size={18} />
          <span>Top Career Matches</span>
        </h2>
      </div>

      {data.top_roles.length === 0 ? (
        <div className="ui-muted">Δεν υπάρχουν ακόμη διαθέσιμες career recommendations.</div>
      ) : (
        <div className="career-role-list">
          {data.top_roles.map((role) => (
            <article key={role.role_slug} className="career-role-card">
              <div className="career-role-top">
                <div>
                  <div className="career-role-title">{role.label}</div>
                  {role.description ? (
                    <div className="career-role-description">{role.description}</div>
                  ) : null}
                </div>

                <div className="career-role-score">
                  <TrendingUp size={16} />
                  <span>{percent(role.score)}</span>
                </div>
              </div>

              <div className="career-role-columns">
                <div className="career-role-box success">
                  <div className="career-role-box-title">
                    <CheckCircle2 size={16} />
                    <span>Strengths</span>
                  </div>

                  {role.strengths.length === 0 ? (
                    <div className="career-role-empty">
                      Δεν υπάρχουν αρκετά strong matches.
                    </div>
                  ) : (
                    <ul className="career-role-listing">
                      {role.strengths.map((x, i) => (
                        <li key={`${role.role_slug}-s-${i}`}>
                          <strong>{formatSkillLabel(x.skill)}</strong> — student {percent(x.student_score)}, role weight{" "}
                          {percent(x.role_weight)}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="career-role-box warning">
                  <div className="career-role-box-title">
                    <AlertTriangle size={16} />
                    <span>Gaps</span>
                  </div>

                  {role.gaps.length === 0 ? (
                    <div className="career-role-empty">
                      Δεν υπάρχουν σημαντικά gaps.
                    </div>
                  ) : (
                    <ul className="career-role-listing">
                      {role.gaps.map((x, i) => (
                        <li key={`${role.role_slug}-g-${i}`}>
                          <strong>{formatSkillLabel(x.skill)}</strong> — student {percent(x.student_score)}, role weight{" "}
                          {percent(x.role_weight)}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>

    <section className="ui-card">
      <div className="career-section-head">
        <h2 className="ui-section-title">
          <BookOpen size={18} />
          <span>Recommended Courses</span>
        </h2>
      </div>

      {data.recommended_courses.length === 0 ? (
        <div className="ui-muted">
          Δεν βρέθηκαν προτεινόμενα μαθήματα για την καλύτερη κατεύθυνση.
        </div>
      ) : (
        <div className="career-course-grid">
          {data.recommended_courses.map((course) => (
            <article key={course.id} className="career-course-card">
              <div className="career-course-top">
                <div>
                  <div className="career-course-title">
                    {course.code} — {course.title}
                  </div>
                  <div className="career-course-subtitle">
                    Semester {course.semester} • {course.ects} ECTS
                  </div>
                </div>

                <div className="career-course-score">{percent(course.score)}</div>
              </div>

              {course.matched_skills.length > 0 && (
                <div className="career-course-block">
                  <div className="career-course-block-title">Matched skills</div>
                  <div className="career-chip-wrap">
                    {course.matched_skills.map((skill) => (
                      <span key={skill} className="career-chip success">
                        {skill}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {course.missing_prereqs.length > 0 && (
                <div className="career-course-block">
                  <div className="career-course-block-title">Missing prereqs</div>
                  <div className="career-chip-wrap">
                    {course.missing_prereqs.map((p) => (
                      <span key={p.id} className="career-chip warning">
                        {p.code} — {p.title}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              <div className="career-course-actions">
                <Link href={`/courses/${course.id}`} className="btn btn-secondary career-link-btn">
                  View course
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

