export const TRACK_LABEL: Record<string, string> = {
  fullstack: "Full Stack",
  data: "Data Engineer",
  ai: "AI Engineer",
  "ai-engineer": "AI Engineer",
};

export type AccountAttempt = {
  quiz_id: string;
  track: string;
  status: string;
  started_at?: string;
  finished_at?: string | null;
  final_score?: number | null;
  level?: string | null;
  certificate_id?: string | null;
};

export type AccountFormFeedback = {
  type: "success" | "error";
  message: string;
} | null;

export function formatWhen(value?: string | null) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString("pt-BR");
}

export function scoreLabel(value?: number | null) {
  if (value == null) return "—";
  return String(Math.round(value));
}
