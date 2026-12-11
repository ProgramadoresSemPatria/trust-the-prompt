const KEY = "ttp-exam";

export type ExamSession = { quizId: string; token: string; area: string };

export function normalizeTrack(area: string): string {
  const value = String(area || "").trim();
  if (value === "ai") return "ai-engineer";
  return value;
}

export function sameTrack(left: string, right: string): boolean {
  return normalizeTrack(left) === normalizeTrack(right);
}

export function examPath(phase: string, quizId: string, area = ""): string {
  if (phase === "quiz") return `/prova?trilha=${encodeURIComponent(area || "fullstack")}`;
  if (phase === "debug") return `/prova/debug?quiz=${encodeURIComponent(quizId)}`;
  if (phase === "lab") return `/prova/aviso?quiz=${encodeURIComponent(quizId)}`;
  if (phase === "defense") return `/prova/projeto?quiz=${encodeURIComponent(quizId)}`;
  return `/prova/resultado?quiz=${encodeURIComponent(quizId)}`;
}

export function rememberExam(quizId: string, token?: string, area?: string) {
  if (typeof window === "undefined" || !quizId) return;
  const stored = loadExam();
  saveExam({
    quizId,
    token: token || stored?.token || "",
    area: area || stored?.area || "",
  });
}

export function saveExam(session: ExamSession) {
  sessionStorage.setItem(KEY, JSON.stringify(session));
}

export function loadExam(): ExamSession | null {
  try {
    const raw = sessionStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as ExamSession) : null;
  } catch {
    return null;
  }
}

export function clearExam() {
  sessionStorage.removeItem(KEY);
}

export function examToken(): string {
  return loadExam()?.token || "";
}

export function examQuizId(): string {
  return loadExam()?.quizId || "";
}
