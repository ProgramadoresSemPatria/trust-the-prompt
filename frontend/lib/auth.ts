import { clearExam } from "@/lib/exam-session";

const ACCESS = "ttp-access";
const REFRESH = "ttp-refresh";
const PROFILE = "ttp-profile";

export type Consent = {
  consent_type: string;
  policy_version: string;
  accepted_at: string;
  revoked_at: string | null;
};

export type ProfileCard = {
  slug: string;
  headline: string;
  github: string;
  linkedin: string;
  contact_email: string;
  is_public: boolean;
  show_contact: boolean;
  has_avatar: boolean;
  has_cv: boolean;
};

export type ProfileStats = {
  completed: number;
  average: number | null;
  highest: number | null;
  lowest: number | null;
  certificates: { id: string; track: string; level?: string | null; score?: number | null }[];
};

export type Profile = {
  id: string;
  full_name: string;
  email: string;
  role: string;
  status?: string;
  created_at?: string;
  joined_at?: string;
  consents?: Consent[];
  card?: ProfileCard | null;
  stats?: ProfileStats | null;
  plan?: string;
  plan_label?: string;
  plan_interval?: string;
  plan_renews_at?: string | null;
  wait_days?: number;
  has_study_path?: boolean;
  kyc_status?: "unverified" | "pending" | "verified" | "declined";
  kyc_verified?: boolean;
};

export const PROFILE_EVENT = "ttp-profile";

/** Vazio = mesmo origin (proxy /api/v1 no Next). Sobrescreva com NEXT_PUBLIC_API_URL se necessário. */
export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

export function safeNext(value: string | null | undefined, fallback = "/avaliacao"): string {
  if (!value) return fallback;
  const next = value.trim();
  if (!next.startsWith("/") || next.startsWith("//") || next.includes("://") || next.includes("\\")) {
    return fallback;
  }
  return next;
}

export function accessToken(): string {
  if (typeof window === "undefined") return "";
  return localStorage.getItem(ACCESS) || "";
}

export function accessAlive(): boolean {
  const token = accessToken();
  if (!token) return false;
  try {
    const part = token.split(".")[1];
    if (!part) return false;
    const json = atob(part.replace(/-/g, "+").replace(/_/g, "/"));
    const payload = JSON.parse(json) as { exp?: number };
    return typeof payload.exp === "number" && payload.exp * 1000 > Date.now() + 2000;
  } catch {
    return false;
  }
}

export function refreshToken(): string {
  if (typeof window === "undefined") return "";
  return localStorage.getItem(REFRESH) || "";
}

export function saveSession(tokens: { access_token: string; refresh_token: string }, user?: Profile) {
  localStorage.setItem(ACCESS, tokens.access_token);
  localStorage.setItem(REFRESH, tokens.refresh_token);
  if (user) localStorage.setItem(PROFILE, JSON.stringify(user));
}

export function saveProfile(user: Profile) {
  localStorage.setItem(PROFILE, JSON.stringify(user));
  window.dispatchEvent(new Event(PROFILE_EVENT));
}

export function clearSession() {
  localStorage.removeItem(ACCESS);
  localStorage.removeItem(REFRESH);
  localStorage.removeItem(PROFILE);
}

export function currentUser(): Profile | null {
  if (typeof window === "undefined") return null;
  try {
    return JSON.parse(localStorage.getItem(PROFILE) || "null");
  } catch {
    return null;
  }
}

export function loginUrl(next = ""): string {
  const path = safeNext(next, "");
  const suffix = path ? `?next=${encodeURIComponent(path)}` : "";
  return `/entrar${suffix}`;
}

export async function logout(next = "/home") {
  const token = accessToken();
  try {
    if (token) {
      await fetch(`${API_BASE}/api/v1/auth/logout`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
    }
  } catch {
    // A sessão local some mesmo se a API não responder.
  }
  clearSession();
  clearExam();
  window.location.href = next;
}
