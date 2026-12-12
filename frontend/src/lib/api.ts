// Typed client for the Tarjem API.
// Every request goes through `request()`, which adds the token and turns
// error responses into exceptions with a readable message.

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const TOKEN_KEY = "tarjem_token";

export type JobStatus = "queued" | "processing" | "completed" | "failed";
export type JobStage = "waiting" | "transcribing" | "indexing" | "summarizing" | "done";

export interface JobSummary {
  id: string;
  title: string;
  original_filename: string;
  status: JobStatus;
  stage: JobStage;
  progress: number;
  duration_seconds: number | null;
  created_at: string;
  completed_at: string | null;
}

export interface Job extends JobSummary {
  size_bytes: number;
  language: string;
  model_name: string | null;
  processing_seconds: number | null;
  error: string | null;
  summary: string | null;
  summary_points: string[] | null;
}

export interface Segment {
  index: number;
  start: number;
  end: number;
  text: string;
}

export interface Transcript {
  job_id: string;
  text: string;
  segments: Segment[];
}

export interface Source {
  start: number;
  end: number;
  text: string;
  score: number;
}

export interface Answer {
  id: string;
  question: string;
  answer: string;
  sources: Source[];
  answered_by: string;
  created_at: string;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null): void {
  try {
    if (token) window.localStorage.setItem(TOKEN_KEY, token);
    else window.localStorage.removeItem(TOKEN_KEY);
  } catch {
    // Storage can be unavailable (private mode); the user will just log in again.
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");

  const response = await fetch(`${API_URL}${path}`, { ...init, headers });
  if (response.status === 401) {
    setToken(null);
  }
  if (!response.ok) {
    let message = `خطأ ${response.status}`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      // body was not JSON
    }
    throw new ApiError(response.status, message);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  register: (email: string, password: string) =>
    request("/api/v1/auth/register", { method: "POST", body: JSON.stringify({ email, password }) }),

  login: async (email: string, password: string) => {
    const result = await request<{ access_token: string }>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setToken(result.access_token);
  },

  me: () => request<{ id: string; email: string }>("/api/v1/auth/me"),

  listJobs: () => request<{ items: JobSummary[]; total: number }>("/api/v1/jobs?limit=50"),

  getJob: (id: string) => request<Job>(`/api/v1/jobs/${id}`),

  getTranscript: (id: string) => request<Transcript>(`/api/v1/jobs/${id}/transcript`),

  uploadJob: (file: File, title: string) => {
    const form = new FormData();
    form.append("file", file);
    if (title) form.append("title", title);
    return request<Job>("/api/v1/jobs", { method: "POST", body: form });
  },

  deleteJob: (id: string) => request<void>(`/api/v1/jobs/${id}`, { method: "DELETE" }),

  retryJob: (id: string) => request<Job>(`/api/v1/jobs/${id}/retry`, { method: "POST" }),

  ask: (id: string, question: string) =>
    request<Answer>(`/api/v1/jobs/${id}/ask`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }),

  listQuestions: (id: string) => request<Answer[]>(`/api/v1/jobs/${id}/questions`),

  // The <audio> tag cannot send an Authorization header, so we download
  // the file with fetch and give the player a local blob URL.
  audioUrl: async (id: string) => {
    const response = await fetch(`${API_URL}/api/v1/jobs/${id}/audio`, {
      headers: { Authorization: `Bearer ${getToken() ?? ""}` },
    });
    if (!response.ok) throw new ApiError(response.status, "تعذر تحميل الصوت");
    return URL.createObjectURL(await response.blob());
  },

  download: async (id: string, format: "txt" | "srt") => {
    const response = await fetch(`${API_URL}/api/v1/jobs/${id}/export?format=${format}`, {
      headers: { Authorization: `Bearer ${getToken() ?? ""}` },
    });
    if (!response.ok) throw new ApiError(response.status, "تعذر التنزيل");
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = `transcript-${id}.${format}`;
    link.click();
    URL.revokeObjectURL(url);
  },
};

export function formatTime(seconds: number): string {
  const total = Math.floor(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const mm = String(m).padStart(2, "0");
  const ss = String(s).padStart(2, "0");
  return h ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}

export const STATUS_LABELS: Record<JobStatus, string> = {
  queued: "في الانتظار",
  processing: "جاري المعالجة",
  completed: "مكتمل",
  failed: "فشل",
};

export const STAGE_LABELS: Record<JobStage, string> = {
  waiting: "في الطابور",
  transcribing: "تفريغ الصوت",
  indexing: "تجهيز البحث",
  summarizing: "كتابة الملخص",
  done: "انتهى",
};
