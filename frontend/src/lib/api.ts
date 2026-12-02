import type {
  Challenge,
  ChallengeReport,
  HintResponse,
  InstructorOverview,
  LabSession,
  LabStart,
  LeaderboardRow,
  LoginResponse,
  MyActivity,
  MyScore,
  SubmitResult,
  User,
  WebAttempt,
  WebExam,
  WebExamInput,
  WebLibrary,
  LibraryLab,
  Course,
  Deployment,
  Capacity,
  Evidence,
} from "./types";

const TOKEN_KEY = "nexis.token";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export const tokenStore = {
  get: () => (typeof window === "undefined" ? null : window.localStorage.getItem(TOKEN_KEY)),
  set: (token: string) => window.localStorage.setItem(TOKEN_KEY, token),
  clear: () => window.localStorage.removeItem(TOKEN_KEY),
};

// Called when the backend rejects the token (expired or invalid), so the app can log out.
let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorized = handler;
}

// FastAPI errors come as {"detail": "text"} or, for validation, {"detail": [{msg, loc}]}.
function errorMessage(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown })?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((d: { msg?: string; loc?: (string | number)[] }) => {
        const field = d.loc?.filter((x) => x !== "body").join(".");
        return field ? `${field}: ${d.msg}` : d.msg;
      })
      .join("; ");
  }
  if (status === 503) return "The service is not available right now.";
  return `Request failed (${status}).`;
}

async function request<T>(path: string, init: RequestInit = {}, auth = true): Promise<T> {
  const headers = new Headers(init.headers);
  if (typeof init.body === "string") headers.set("Content-Type", "application/json"); // FormData sets its own
  const token = auth ? tokenStore.get() : null;
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let res: Response;
  try {
    res = await fetch(path, { ...init, headers });
  } catch {
    throw new ApiError(0, "Cannot reach the NEXIS server. Is the backend running?");
  }
  const text = await res.text();
  let body: unknown = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = null;
  }
  if (!res.ok) {
    if (res.status === 401 && auth && token) onUnauthorized();
    if (res.status >= 500 && !body) {
      // Either the backend failed, or the Next.js proxy could not reach it at all.
      throw new ApiError(res.status, `The NEXIS server could not complete this request (error ${res.status}). Check that the backend is running.`);
    }
    throw new ApiError(res.status, errorMessage(body, res.status));
  }
  return body as T;
}

const post = <T>(path: string, data?: unknown) =>
  request<T>(path, { method: "POST", body: data === undefined ? undefined : JSON.stringify(data) });
const patch = <T>(path: string, data: unknown) => request<T>(path, { method: "PATCH", body: JSON.stringify(data) });
const del = (path: string) => request<null>(path, { method: "DELETE" });

export const api = {
  login: (email: string, password: string) =>
    request<LoginResponse>("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }, false),
  register: (full_name: string, email: string, password: string) =>
    request<User>("/api/auth/register", { method: "POST", body: JSON.stringify({ full_name, email, password }) }, false),
  me: () => request<User>("/api/auth/me"),

  challenges: (filters: { category?: string; difficulty?: string } = {}) => {
    const q = new URLSearchParams(Object.entries(filters).filter(([, v]) => v) as [string, string][]);
    return request<Challenge[]>(`/api/challenges${q.size ? `?${q}` : ""}`);
  },
  challenge: (id: number) => request<Challenge>(`/api/challenges/${id}`),
  submitFlag: (id: number, flag: string) => post<SubmitResult>(`/api/challenges/${id}/submit`, { flag }),
  myScore: () => request<MyScore>("/api/challenges/my-score"),
  lastOpened: () => request<{ challenge_id: number | null }>("/api/challenges/last-opened"),
  leaderboard: () => request<LeaderboardRow[]>("/api/challenges/leaderboard"),
  createChallenge: (data: Record<string, unknown>) => post<Challenge>("/api/challenges", data),

  myActivity: () => request<MyActivity>("/api/analytics/me"),
  instructorOverview: () => request<InstructorOverview>("/api/analytics/instructor/overview"),

  hint: (challenge_id: number, question: string) => post<HintResponse>("/api/ai/hint", { challenge_id, question }),
  report: (challenge_id: number) => request<ChallengeReport>(`/api/ai/reports/${challenge_id}`),

  startLab: (challenge_id: number) => post<LabStart>(`/api/labs/start/${challenge_id}`),
  myLabs: () => request<LabSession[]>("/api/labs/mine"),
  stopLab: (session_id: number) => request<{ status: string }>(`/api/labs/${session_id}`, { method: "DELETE" }),

  webLibrary: () => request<WebLibrary>("/api/web-labs"),
  webExams: () => request<WebExam[]>("/api/web-labs/quizzes"),
  startExam: (quiz_id: string) => post<WebAttempt>(`/api/web-labs/quizzes/${quiz_id}/start`),
  currentExam: () => request<WebAttempt | null>("/api/web-labs/attempts/current"),
  markLab: (attempt_id: number, index: number, solved: boolean) =>
    post<WebAttempt>(`/api/web-labs/attempts/${attempt_id}/labs/${index}/solved`, { solved }),
  finishExam: (attempt_id: number) => post<WebAttempt>(`/api/web-labs/attempts/${attempt_id}/finish`),
  allExamAttempts: (quiz_id?: string) => request<WebAttempt[]>(`/api/web-labs/attempts${quiz_id ? `?quiz_id=${quiz_id}` : ""}`),
  unlockExam: (attempt_id: number) => post<WebAttempt>(`/api/web-labs/attempts/${attempt_id}/reset`),

  // Instructor: exam setup and the library
  createExam: (data: WebExamInput) => post<WebExam>("/api/web-labs/quizzes", data),
  updateExam: (id: string, data: Partial<WebExamInput>) => patch<WebExam>(`/api/web-labs/quizzes/${id}`, data),
  deleteExam: (id: string) => del(`/api/web-labs/quizzes/${id}`),
  addExamLab: (id: string, lab: { title: string; url: string }) => post<WebExam>(`/api/web-labs/quizzes/${id}/labs`, lab),
  removeExamLab: (id: string, labId: number) => request<WebExam>(`/api/web-labs/quizzes/${id}/labs/${labId}`, { method: "DELETE" }),
  addLibraryLab: (lab: Omit<LibraryLab, "id">) => post<LibraryLab>("/api/web-labs/library", lab),
  updateLibraryLab: (id: number, lab: Partial<Omit<LibraryLab, "id">>) => patch<LibraryLab>(`/api/web-labs/library/${id}`, lab),
  deleteLibraryLab: (id: number) => del(`/api/web-labs/library/${id}`),

  // Instructor: courses and deployments
  courses: () => request<Course[]>("/api/courses"),
  addCourse: (name: string) => post<Course>("/api/courses", { name }),
  renameCourse: (id: number, name: string) => patch<Course>(`/api/courses/${id}`, { name }),
  deleteCourse: (id: number) => del(`/api/courses/${id}`),
  capacity: () => request<Capacity>("/api/deployments/capacity"),
  deployments: () => request<Deployment[]>("/api/deployments"),
  deploy: (data: { course_id: number; challenge_id: number; students: number }) => post<Deployment>("/api/deployments", data),

  // Screenshot evidence
  uploadEvidence: (challenge_id: number, file: File, note: string) => {
    const body = new FormData();
    body.append("file", file);
    body.append("note", note);
    return request<Evidence>(`/api/challenges/${challenge_id}/evidence`, { method: "POST", body });
  },
  myEvidence: (challenge_id: number) => request<Evidence[]>(`/api/challenges/${challenge_id}/evidence`),
  evidenceQueue: (status?: string) => request<Evidence[]>(`/api/challenges/evidence${status ? `?status=${status}` : ""}`),
  reviewEvidence: (id: number, decision: "accepted" | "rejected", feedback: string) =>
    post<Evidence>(`/api/challenges/evidence/${id}/review`, { decision, feedback }),
  /** The image needs the login header, so it is fetched as a blob and shown through an object URL. */
  evidenceImage: async (id: number) => {
    const res = await fetch(`/api/challenges/evidence/${id}/image`, { headers: { Authorization: `Bearer ${tokenStore.get()}` } });
    if (!res.ok) throw new ApiError(res.status, "Could not load the screenshot.");
    return URL.createObjectURL(await res.blob());
  },
};
