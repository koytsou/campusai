import { apiFetch } from "@/src/lib/api/client";

/* =========================
   AUTH
========================= */

export type LoginResponse = {
  access_token: string;
  token_type: string;
};

export async function login(username: string, password: string) {
  // OAuth2 password flow: form-urlencoded
  const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username, password }),
  });

  if (!res.ok) {
    const txt = await res.text().catch(() => "");
    throw new Error(txt || "Login failed");
  }

  return (await res.json()) as LoginResponse;
}

/* =========================
   USER
========================= */

export type MeResponse = {
  id: number;
  email: string;
  role: string;
  program_id: number | null;
  program_code: string | null;
  program_title: string | null;
  full_name: string | null;
};

export async function getMe() {
  return apiFetch<MeResponse>("/users/me");
}

/* =========================
   PROGRESS
========================= */

export type ProgressOut = {
  user_id: number;
  ects_completed: number;
  ects_total_program: number;
  gpa: number;
};

export async function getProgress() {
  return apiFetch<ProgressOut>("/progress");
}

/* =========================
   COURSES
========================= */

export type CourseResponse = {
  id: number;
  title: string;
  code: string;
  ects: number;
  semester: number;
  program_id: number;
  description?: string | null;
};

export async function getCourse(courseId: number) {
  return apiFetch<CourseResponse>(`/courses/${courseId}`);
}

export type CourseUpdatePayload = {
  code?: string;
  title?: string;
  description?: string | null;
  semester?: number;
  ects?: number;
};

export async function listCourses(params?: {
  program_id?: number;
  semester?: number;
  q?: string;
}) {
  const qs = new URLSearchParams();
  if (params?.program_id != null) qs.set("program_id", String(params.program_id));
  if (params?.semester != null) qs.set("semester", String(params.semester));
  if (params?.q) qs.set("q", params.q);

  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<CourseResponse[]>(`/courses${suffix}`);
}

export async function createCourse(payload: {
  program_id: number;
  code: string;
  title: string;
  description?: string | null;
  semester: number;
  ects: number;
}) {
  return apiFetch<CourseResponse>(`/courses`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateCourse(courseId: number, payload: CourseUpdatePayload) {
  return apiFetch<CourseResponse>(`/courses/${courseId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteCourse(courseId: number) {
  return apiFetch<void>(`/courses/${courseId}`, { method: "DELETE" });
}

/* =========================
   RECOMMENDATIONS
========================= */

export type NextCourse = {
  id: number;
  title: string;
  code: string;
  ects: number;
  semester: number;
  program_id: number;

  eligible: boolean;
  missing_prereqs: Array<{ id: number; title?: string; code?: string }>;
  needs_revision: boolean;
  last_quiz_score?: number | null;

  reasons?: string[];
  revision_topics?: string[];
};

export type NextCoursesResponse = {
  program_id: number;
  recommended_now: NextCourse[];
  to_unlock: NextCourse[];
  weak_topics: string[];
};

export async function getNextCourses() {
  return apiFetch<NextCoursesResponse>("/recommendations/next-courses");
}

export type WhyCourseResponse = {
  course_id: number;
  reasons: string[];
  missing_prereqs: Array<{
    id?: number;
    course_id?: number;
  }>;
  weak_topics?: string[];
  needs_revision: boolean;
  last_quiz_score?: number | null;
};

export async function getWhyCourse(courseId: number) {
  return apiFetch<WhyCourseResponse>(`/recommendations/why/${courseId}`);
}

/* =========================
   QUIZ
========================= */

export type GenerateQuizRequest = {
  course_id: number;
  num_questions?: number;
  difficulty?: "easy" | "medium" | "hard" | "auto";
};

export type QuizQuestion = {
  id: number;
  question_text: string;
  options: Record<"A" | "B" | "C" | "D", string>;
  explanation?: string | null;
  topic?: string | null;
};

export type QuizDetailResponse = {
  id: number;
  course_id: number;
  difficulty: string;
  mode: "normal" | "revision" | string;
  num_questions: number;
  revision_topics?: Array<string | null> | null;
  questions: QuizQuestion[];
};

export async function generateQuiz(
  courseId: number,
  numQuestions = 5,
  difficulty: GenerateQuizRequest["difficulty"] = "auto"
) {
  return apiFetch<QuizDetailResponse>("/quiz/generate", {
    method: "POST",
    body: JSON.stringify({
      course_id: courseId,
      num_questions: numQuestions,
      difficulty,
    }),
  });
}

/**
 * Revision quiz generation (backend: POST /quiz/revision/:courseId?num_questions=...)
 */
export async function generateRevisionQuiz(courseId: number, numQuestions = 5) {
  return apiFetch<QuizDetailResponse>(
    `/quiz/revision/${courseId}?num_questions=${numQuestions}`,
    {
      method: "POST",
    }
  );
}

export type SubmitQuizPayload = {
  answers: Record<number, string>; // question_id -> "A"/"B"/"C"/"D"
};

export type SubmitQuizResponse = {
  quiz_id: number;
  score: number;
  total_questions: number;
  correct_count: number;
  results: Array<{
    question_id: number;
    selected_option: string | null;
    correct_option: string;
    is_correct: boolean;
    explanation?: string | null;
    topic?: string | null;
  }>;
};

export async function submitQuiz(
  quizId: number,
  payload: SubmitQuizPayload
): Promise<SubmitQuizResponse> {
  return apiFetch<SubmitQuizResponse>(`/quiz/${quizId}/submit`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/* =========================
   PROGRAMS
========================= */

export type ProgramDashboardResponse = {
  program: {
    id: number;
    code: string;
    title: string;
    ects_required: number;
  };
  semesters: Record<
    string,
    Array<{
      id: number;
      code: string;
      title: string;
      ects: number;
    }>
  >;
};

export async function getProgramDashboard(programId: number) {
  return apiFetch<ProgramDashboardResponse>(`/programs/${programId}/dashboard`);
}

/* =========================
   ENROLLMENTS (PROGRESS)
========================= */

export type EnrollmentStatus = "enrolled" | "in_progress" | "passed";

export type EnrollmentUpsertPayload = {
  course_id: number;
  status: EnrollmentStatus;
  grade?: number | null;
};

export type EnrollmentUpsertResponse = {
  id: number;
  user_id: number;
  course_id: number;
  status: EnrollmentStatus;
  grade?: number | null;
};

export async function upsertEnrollment(payload: EnrollmentUpsertPayload) {
  return apiFetch<EnrollmentUpsertResponse>("/progress/enrollments", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export type Enrollment = {
  id: number;
  user_id: number;
  course_id: number;
  status: EnrollmentStatus;
  grade: number | null;
};

export async function getMyEnrollments() {
  return apiFetch<Enrollment[]>("/progress/enrollments");
}

/* =========================
   CHAT
========================= */

export type ChatMode = "auto" | "campus" | "general" | "hybrid";

export type ChatAskIn = {
  question: string;
  top_k?: number;
  program_id?: number | null;
  course_id?: number | null;
  include_progress?: boolean;
  mode?: ChatMode;
};

export type ChatSourceOut = {
  id: number;
  title: string;
  score: number;
  snippet?: string | null;
};

export type ChatActionOut = {
  type: "start_revision_quiz" | "open_attempts";
  course_id?: number | null;
  topics?: string[] | null;
  url?: string | null;
};

export type ChatAskOut = {
  answer: string;
  sources: ChatSourceOut[];
  actions?: ChatActionOut[] | null;
};

export async function askChat(payload: ChatAskIn): Promise<ChatAskOut> {
  return apiFetch<ChatAskOut>(`/chat/ask`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/* =========================
   CHAT HISTORY (NEW)
========================= */

export type ChatHistoryItem = {
  role: "user" | "assistant";
  content: string;
  mode?: string | null;
};

export type ChatHistoryOut = {
  items: ChatHistoryItem[];
};

export async function getChatHistory(
  mode?: ChatMode,
  limit = 30
): Promise<ChatHistoryOut> {
  const qs = new URLSearchParams();
  if (mode) qs.set("mode", mode);
  qs.set("limit", String(limit));
  return apiFetch<ChatHistoryOut>(`/chat/history?${qs.toString()}`);
}

export async function clearChatHistory() {
  return apiFetch<void>("/chat/history", { method: "DELETE" });
}

/* =========================
   ADMIN
========================= */

export type AdminDashboardOut = {
  message: string;
  admin_id: number;
  email: string;
  role: string;
};

export type AdminUserOut = {
  id: number;
  email: string;
  role: "student" | "admin";
  program_id?: number | null;
};

export type AdminSetUserProgramIn = {
  program_id?: number | null;
};
export type AdminSetRoleIn = {
  role: "student" | "admin";
};

export type AdminRevokeSessionsOut = {
  revoked_refresh_tokens: number;
};

export async function adminSetUserProgram(
  userId: number,
  programId: number | null
) {
  return apiFetch<AdminUserOut>(`/admin/users/${userId}/program`, {
    method: "PATCH",
    body: JSON.stringify({ program_id: programId } satisfies AdminSetUserProgramIn),
  });
}
export async function adminDashboard() {
  return apiFetch<AdminDashboardOut>("/admin/dashboard");
}

export async function adminListUsers() {
  return apiFetch<AdminUserOut[]>("/admin/users");
}

export async function adminSetUserRole(userId: number, role: "student" | "admin") {
  return apiFetch<AdminUserOut>(`/admin/users/${userId}/role`, {
    method: "PATCH",
    body: JSON.stringify({ role } satisfies AdminSetRoleIn),
  });
}

export async function adminRevokeSessions(userId: number) {
  return apiFetch<AdminRevokeSessionsOut>(`/admin/users/${userId}/revoke-sessions`, {
    method: "POST",
  });
}

export type AdminEnrollmentOut = {
  user_id: number;
  course_id: number;
  course_code: string;
  course_title: string;
  status: "enrolled" | "in_progress" | "passed" | "failed";
  grade: number | null;
};

export type AdminEnrollmentUpsertIn = {
  status: "enrolled" | "in_progress" | "passed" | "failed";
  grade?: number | null;
};

export async function adminListUserEnrollments(userId: number) {
  return apiFetch<AdminEnrollmentOut[]>(`/admin/users/${userId}/enrollments`);
}

export async function adminUpsertUserEnrollment(
  userId: number,
  courseId: number,
  payload: AdminEnrollmentUpsertIn
) {
  return apiFetch<AdminEnrollmentOut>(
    `/admin/users/${userId}/enrollments/${courseId}`,
    {
      method: "PUT",
      body: JSON.stringify(payload),
    }
  );
}

export async function adminDeleteUserEnrollment(userId: number, courseId: number) {
  return apiFetch<void>(`/admin/users/${userId}/enrollments/${courseId}`, {
    method: "DELETE",
  });
}

/* =========================
   ADMIN — PROGRAMS
========================= */

export type AdminProgramOut = {
  id: number;
  code: string;
  title: string;
  description?: string | null;
  ects_required: number;
  department_id?: number | null;
};

export type AdminProgramCreate = {
  code: string;
  title: string;
  description?: string | null;
  ects_required?: number;
  department_id?: number | null;
};

export type AdminProgramUpdate = {
  code?: string;
  title?: string;
  description?: string | null;
  ects_required?: number;
  department_id?: number | null;
};

export function adminListPrograms() {
  return apiFetch<AdminProgramOut[]>("/admin/programs");
}

export function adminCreateProgram(payload: AdminProgramCreate) {
  return apiFetch<AdminProgramOut>("/admin/programs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function adminUpdateProgram(programId: number, payload: AdminProgramUpdate) {
  return apiFetch<AdminProgramOut>(`/admin/programs/${programId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function adminDeleteProgram(programId: number) {
  return apiFetch<void>(`/admin/programs/${programId}`, { method: "DELETE" });
}

/* =========================
   ADMIN (Programs/Courses)
========================= */

export type AdminCourseOut = {
  id: number;
  program_id: number;
  code: string;
  title: string;
  description?: string | null;
  semester: number;
  ects: number;
};

export async function adminListAllCourses() {
  return apiFetch<AdminCourseOut[]>(`/courses`);
}

export type AdminCourseCreate = {
  program_id: number;
  code: string;
  title: string;
  description?: string | null;
  semester: number;
  ects: number;
};

export type AdminCourseUpdate = Partial<{
  code: string;
  title: string;
  description: string | null;
  semester: number;
  ects: number;
}>;

export async function adminListCourses(programId: number) {
  return apiFetch<AdminCourseOut[]>(`/courses?program_id=${programId}`);
}

export async function adminCreateCourse(payload: AdminCourseCreate) {
  return apiFetch<AdminCourseOut>(`/courses`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function adminUpdateCourse(courseId: number, payload: AdminCourseUpdate) {
  return apiFetch<AdminCourseOut>(`/courses/${courseId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

/* =========================
   ADMIN — COURSES (Safe delete + Force delete)
========================= */

export type CourseDeleteInfoOut = {
  course_id: number;
  blocking_prereq_for_courses: Array<{ id: number; code: string; title: string }>;
  enrollments_count: number;
  quizzes_count: number;
};

export async function adminCourseDeleteInfo(courseId: number) {
  return apiFetch<CourseDeleteInfoOut>(`/courses/${courseId}/delete-info`);
}

// ⬅️ αν υπήρχε ήδη, αντικαταστάθηκε: ίδιο όνομα, απλά προσθέτει force
export async function adminDeleteCourse(courseId: number, force = false) {
  const qs = force ? "?force=true" : "";
  return apiFetch<void>(`/courses/${courseId}${qs}`, { method: "DELETE" });
}

/* =========================
   ADMIN - COURSE MATERIALS (UPLOAD)
========================= */

export async function adminUploadCourseMaterial(courseId: number, title: string, file: File) {
  const fd = new FormData();
  fd.append("title", title);
  fd.append("file", file);

  return apiFetch(`/admin/courses/${courseId}/materials/upload`, {
    method: "POST",
    body: fd,
    // ⚠️ ΜΗΝ βάλεις Content-Type. Το browser βάζει σωστό boundary.
  });
}

/* =========================
   ADMIN - PREREQUISITES
========================= */

// ✅ NEW: output shape for POST /prerequisites (as requested)
export type AdminPrereqOut = {
  id: number;
  course_id: number;
  prereq_course_id: number;
};

export async function adminAddPrereq(payload: {
  course_id: number;
  prereq_course_id: number;
}) {
  return apiFetch<AdminPrereqOut>("/prerequisites", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// ✅ NEW: Mini course shape used in prereq pairs
export type AdminCourseMini = {
  id: number;
  code: string;
  title: string;
  ects?: number | null;
};

// ✅ UPDATED: prereq pair now returns nested course objects (not ids)
export type AdminPrereqPairOut = {
  id: number;
  course: AdminCourseMini;
  prerequisite: AdminCourseMini;
};

export async function adminListProgramPrereqs(programId: number) {
  // ⚠️ returns an array directly (no { pairs: [...] })
  return apiFetch<AdminPrereqPairOut[]>(`/prerequisites/for-program/${programId}`);
}

export async function adminDeletePrereq(courseId: number, prereqCourseId: number) {
  return apiFetch<void>(`/prerequisites/${courseId}/${prereqCourseId}`, {
    method: "DELETE",
  });
}
export type SkillScoreOut = {
  skill: string;
  score: number;
};

export type RoleSkillExplainOut = {
  skill: string;
  student_score: number;
  role_weight: number;
};

export type CareerRoleOut = {
  role_slug: string;
  label: string;
  description?: string | null;
  score: number;
  strengths: RoleSkillExplainOut[];
  moderate: RoleSkillExplainOut[];
  gaps: RoleSkillExplainOut[];
};

export type CareerCourseOut = {
  id: number;
  code: string;
  title: string;
  semester: number;
  ects: number;
  score: number;
  matched_skills: string[];
  missing_prereqs: Array<{
    id: number;
    code: string;
    title: string;
  }>;
};

export type CareerRecommendationsOut = {
  user_id: number;
  top_skills: SkillScoreOut[];
  top_roles: CareerRoleOut[];
  recommended_courses: CareerCourseOut[];
};

export async function getCareerRecommendations() {
  return apiFetch<CareerRecommendationsOut>("/recommendations/career");
}