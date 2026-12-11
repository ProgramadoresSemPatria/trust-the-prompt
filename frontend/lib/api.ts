import { API_BASE, accessToken, clearSession, loginUrl, refreshToken, saveSession } from "@/lib/auth";
import { examToken, loadExam } from "@/lib/exam-session";

function detail(data: unknown, fallback: string): string {
  if (!data || typeof data !== "object") return fallback;
  const body = data as { detail?: unknown; error?: unknown };
  if (typeof body.error === "string") return body.error;
  if (typeof body.detail === "string") return body.detail;
  if (body.detail && typeof body.detail === "object" && !Array.isArray(body.detail)) {
    const nested = body.detail as { error?: unknown; msg?: unknown };
    if (typeof nested.error === "string") return nested.error;
    if (typeof nested.msg === "string") return nested.msg;
  }
  if (Array.isArray(body.detail)) {
    return body.detail.map((item) => (item && typeof item === "object" && "msg" in item ? String((item as { msg: string }).msg) : "")).filter(Boolean).join(" ") || fallback;
  }
  return fallback;
}

function extra(data: unknown): Record<string, unknown> {
  if (!data || typeof data !== "object") return {};
  const body = data as { detail?: unknown };
  if (body.detail && typeof body.detail === "object" && !Array.isArray(body.detail)) {
    return body.detail as Record<string, unknown>;
  }
  return {};
}

let refreshing: Promise<boolean> | null = null;

async function tryRefresh(): Promise<boolean> {
  const token = refreshToken();
  if (!token) return false;
  if (!refreshing) {
    refreshing = fetch(`${API_BASE}/api/v1/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: token }),
    })
      .then(async (response) => {
        if (!response.ok) return false;
        const payload = await response.json();
        saveSession(payload);
        return true;
      })
      .catch(() => false)
      .finally(() => {
        refreshing = null;
      });
  }
  return refreshing;
}

async function request(path: string, body?: unknown, method = "POST", retried = false): Promise<any> {
  const token = accessToken();
  const privatePath =
    path.startsWith("/api/v1/assessments") || path.startsWith("/api/v1/me") || path.startsWith("/api/v1/study-trail");
  if (!token && typeof window !== "undefined" && privatePath) {
    window.location.href = loginUrl(window.location.pathname + window.location.search);
    return { error: "Entre na conta para continuar." };
  }
  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const payload = await response.json().catch(() => ({}));
  if (response.status === 401 && typeof window !== "undefined") {
    if (!retried && path !== "/api/v1/auth/refresh" && path !== "/api/v1/auth/logout" && (await tryRefresh())) {
      return request(path, body, method, true);
    }
    clearSession();
    window.location.href = loginUrl(window.location.pathname + window.location.search);
    return { error: "Sessão expirada. Entre de novo." };
  }
  if (!response.ok) return { error: detail(payload, "Não foi possível concluir."), ...extra(payload) };
  return payload;
}

function examBody(extra: Record<string, unknown> = {}) {
  const exam = loadExam();
  return {
    quizId: extra.quizId || exam?.quizId || "",
    token: extra.token || examToken(),
    ...extra,
  };
}

export function startQuiz(area: string, languages: string[]) {
  return request("/api/v1/assessments", { area, languages });
}

export function currentAssessment() {
  return request("/api/v1/assessments/current", undefined, "GET");
}

export function progress(quizId?: string) {
  return request("/api/v1/assessments/progress", examBody({ quizId }));
}

export type GenerationItemSlot = {
  slot: number;
  status: string;
  ready: boolean;
  used_fallback?: boolean;
};

export type GenerationStatusPayload = {
  quizId?: string;
  generation?: {
    debug?: string;
    lab?: string;
    prefetch?: Record<string, unknown>;
    pipeline?: Record<string, unknown>;
    items?: Record<string, GenerationItemSlot[]>;
    stream?: {
      phase?: string;
      status?: "running" | "done" | "partial" | "failed";
      expectedTotal?: number;
      readyCount?: number;
      items?: Array<GenerationItemSlot & { content?: unknown }>;
      nextCursor?: number;
      pending?: boolean;
      terminal?: boolean;
    };
  };
};

export function fetchGenerationStatus(
  quizId: string,
  opts?: { phase?: string; after?: number },
): Promise<GenerationStatusPayload> {
  const id = quizId || loadExam()?.quizId || "";
  const params = new URLSearchParams({ quizId: id });
  if (opts?.phase) params.set("phase", opts.phase);
  if (typeof opts?.after === "number" && opts.after >= 0) params.set("after", String(opts.after));
  return request(`/api/v1/assessments/generation?${params.toString()}`, undefined, "GET");
}

export function enterExamPhase(phase: string, quizId?: string) {
  return request("/api/v1/assessments/phase-enter", examBody({ quizId, kind: phase, phase }));
}

export function saveDraft(kind: string, extra: Record<string, unknown>) {
  return request("/api/v1/assessments/draft", examBody({ kind, ...extra }));
}

export function gradeQuiz(body: Record<string, unknown>) {
  return request("/api/v1/assessments/grade", examBody(body));
}

export function loadDebug(quizId?: string) {
  return request("/api/v1/assessments/debug", examBody({ quizId }));
}

export function runDebug(body: Record<string, unknown>) {
  return request("/api/v1/assessments/debug/run", examBody(body));
}

export function saveDebug(body: Record<string, unknown>) {
  return request("/api/v1/assessments/debug/save", examBody(body));
}

export function loadProject(quizId?: string) {
  return request("/api/v1/assessments/project", examBody({ quizId }));
}

export function chatProject(body: Record<string, unknown>) {
  return request("/api/v1/assessments/project/chat", examBody(body));
}

export function saveProject(body: Record<string, unknown>) {
  return request("/api/v1/assessments/project/save", examBody(body));
}

export function runTerminal(body: Record<string, unknown>) {
  return request("/api/v1/assessments/project/run", examBody(body));
}

export function saveDefense(body: Record<string, unknown>) {
  return request("/api/v1/assessments/defense", examBody(body));
}

export function loadScore(body: Record<string, unknown>) {
  return request("/api/v1/assessments/score", examBody(body));
}

export function issueCertificate(quizId?: string) {
  return request("/api/v1/assessments/certificate", examBody({ quizId }));
}

export function verifyCertificate(id: string) {
  return request(`/api/v1/verify/${id}`, undefined, "GET");
}

export function listTracks() {
  return request("/api/v1/tracks", undefined, "GET");
}

export function fetchMe() {
  return request("/api/v1/me", undefined, "GET");
}

export function startKycSession() {
  return request("/api/v1/me/kyc/start");
}

export function fetchPlans() {
  return request("/api/v1/plans", undefined, "GET");
}

export function checkoutPlan(interval: string, method: string) {
  return request("/api/v1/me/plan", { interval, method });
}

export function cancelPlan() {
  return request("/api/v1/me/plan/cancel");
}

export function updateMe(full_name: string) {
  return request("/api/v1/me", { full_name }, "PATCH");
}

export function updatePassword(current_password: string, new_password: string) {
  return request("/api/v1/me/password", { current_password, new_password });
}

export function updateConsents(allow_public_certificate_name: boolean) {
  return request("/api/v1/me/consents", { allow_public_certificate_name }, "PATCH");
}

export function listAssessments() {
  return request("/api/v1/assessments", undefined, "GET");
}

export function fetchStudyStatus() {
  return request("/api/v1/study-trail/status", undefined, "GET");
}

export function fetchStudyTrail() {
  return request("/api/v1/study-trail", undefined, "GET");
}

export function generateStudyTrail() {
  return request("/api/v1/study-trail/generate");
}

export function setStudyHours(hours: number) {
  return request("/api/v1/study-trail/hours", { hours });
}

export function completeStudyStep(step_id: string) {
  return request("/api/v1/study-trail/steps/complete", { step_id });
}

export function gradeStudyCheckpoint(step_id: string, answers: number[]) {
  return request("/api/v1/study-trail/checkpoint", { step_id, answers });
}

export function finishStudyReview(id: string) {
  return request(`/api/v1/study-trail/reviews/${encodeURIComponent(id)}`);
}

export function fetchStudyResource(slug: string) {
  return request(`/api/v1/study-trail/resources/${encodeURIComponent(slug)}`, undefined, "GET");
}

export function abandonAssessment(quizId: string) {
  return request("/api/v1/assessments/abandon", examBody({ quizId }));
}

export function updateCard(card: {
  headline: string;
  github: string;
  linkedin: string;
  contact_email: string;
  slug: string;
  is_public: boolean;
  show_contact: boolean;
}) {
  return request("/api/v1/me/card", card, "PATCH");
}

export function fetchPublicProfile(slug: string) {
  return request(`/api/v1/u/${encodeURIComponent(slug)}`, undefined, "GET");
}

export function fetchRanking(track = "fullstack") {
  const slug = encodeURIComponent(track || "fullstack");
  return request(`/api/v1/ranking?track=${slug}`, undefined, "GET");
}

async function sendFile(path: string, file: File, retried = false): Promise<any> {
  const token = accessToken();
  if (!token && typeof window !== "undefined") {
    window.location.href = loginUrl(window.location.pathname + window.location.search);
    return { error: "Entre na conta para continuar." };
  }
  const body = new FormData();
  body.append("file", file);
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body,
  });
  const payload = await response.json().catch(() => ({}));
  if (response.status === 401 && typeof window !== "undefined") {
    if (!retried && (await tryRefresh())) {
      return sendFile(path, file, true);
    }
    clearSession();
    window.location.href = loginUrl(window.location.pathname + window.location.search);
    return { error: "Sessão expirada. Entre de novo." };
  }
  if (!response.ok) return { error: detail(payload, "Não foi possível enviar o arquivo.") };
  return payload;
}

export function uploadAvatar(file: File) {
  return sendFile("/api/v1/me/avatar", file);
}

export function uploadCv(file: File) {
  return sendFile("/api/v1/me/cv", file);
}

export function deleteAvatar() {
  return request("/api/v1/me/avatar", undefined, "DELETE");
}

export function deleteCv() {
  return request("/api/v1/me/cv", undefined, "DELETE");
}

export async function readPrivateFile(
  path: string,
): Promise<{ blob: Blob; error?: never } | { blob?: never; error: string }> {
  async function read(retried: boolean): Promise<{ blob: Blob; error?: never } | { blob?: never; error: string }> {
    const token = accessToken();
    if (!token && typeof window !== "undefined") {
      window.location.href = loginUrl(window.location.pathname + window.location.search);
      return { error: "Entre na conta para continuar." };
    }

    const response = await fetch(`${API_BASE}${path}`, {
      method: "GET",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (response.status === 401 && typeof window !== "undefined") {
      if (!retried && (await tryRefresh())) return read(true);
      clearSession();
      window.location.href = loginUrl(window.location.pathname + window.location.search);
      return { error: "Sessão expirada. Entre de novo." };
    }
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      return { error: detail(payload, "Não foi possível carregar o arquivo.") };
    }
    return { blob: await response.blob() };
  }

  return read(false);
}

export function publicAvatarUrl(slug: string) {
  return `${API_BASE}/api/v1/u/${encodeURIComponent(slug)}/avatar`;
}

export function publicCvUrl(slug: string) {
  return `${API_BASE}/api/v1/u/${encodeURIComponent(slug)}/cv`;
}

const pending = new Map<string, Promise<any>>();

export function preloadLab(quizId: string): Promise<any> {
  const current = pending.get(quizId);
  if (current) return current;
  const requestPromise = loadProject(quizId)
    .then((payload) => {
      if (payload?.error || payload?.status === "generating") pending.delete(quizId);
      return payload;
    })
    .catch(() => {
      pending.delete(quizId);
      return { error: "Não foi possível abrir o laboratório." };
    });
  pending.set(quizId, requestPromise);
  return requestPromise;
}
