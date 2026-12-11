"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  abandonAssessment,
  currentAssessment,
  deleteAvatar,
  deleteCv,
  fetchMe,
  listAssessments,
  progress,
  readPrivateFile,
  startKycSession,
  updateCard,
  updateMe,
  updatePassword,
  uploadAvatar,
  uploadCv,
  verifyCertificate,
} from "@/lib/api";
import { accessToken, currentUser, loginUrl, saveProfile, saveSession, type Profile } from "@/lib/auth";
import { examPath, rememberExam } from "@/lib/exam-session";
import type { AccountAttempt, AccountFormFeedback } from "./account-format";

type PublicCardDraft = {
  headline: string;
  github: string;
  linkedin: string;
  contact_email: string;
  slug: string;
  is_public: boolean;
  show_contact: boolean;
};

export type AccountDraft = {
  fullName: string;
  card: PublicCardDraft;
};

type BusyAction = "name" | "password" | "card" | "link" | "avatar" | "cv" | "cvDownload" | "abandon" | "resume" | "history" | "kyc" | "kycRefresh";

type AssessmentsPayload = {
  attempts?: AccountAttempt[];
  locks?: Record<string, string>;
};

export type VerifiedCertificate = {
  id: string;
  valid: boolean;
  valid_until?: string | null;
  payload: {
    quiz_id?: string;
    track?: string;
    name?: string;
    level?: string | null;
    score?: number | null;
    areas?: { name: string; score: number }[];
    validation_confidence?: { level: string; reasons: string[] };
    issued_at?: string;
    valid_until?: string | null;
  } | null;
};

export type CurrentAssessment = {
  quizId?: string | null;
  phase?: string;
};

type InitialLoad = {
  profile: Profile | null;
  accountError: string;
  attempts: AccountAttempt[];
  locks: Record<string, string>;
  historyError: string;
  avatarBlob: Blob | null;
  avatarError: string;
  currentAssessment: CurrentAssessment | null;
  currentAssessmentError: string;
  certificate: VerifiedCertificate | null;
  certificateError: string;
};

function draftFromProfile(profile: Profile): AccountDraft {
  return {
    fullName: profile.full_name || "",
    card: {
      headline: profile.card?.headline || "",
      github: profile.card?.github || "",
      linkedin: profile.card?.linkedin || "",
      contact_email: profile.card?.contact_email || "",
      slug: profile.card?.slug || "",
      is_public: Boolean(profile.card?.is_public),
      show_contact: Boolean(profile.card?.show_contact),
    },
  };
}

function payloadError(payload: unknown): string | null {
  if (payload && typeof payload === "object" && "error" in payload && typeof payload.error === "string") {
    return payload.error;
  }
  return null;
}

function errorMessage(error: unknown, fallback: string) {
  return error instanceof Error && error.message ? error.message : fallback;
}

export function useAccount() {
  const [user, setUser] = useState<Profile | null>(null);
  const [draft, setDraft] = useState<AccountDraft | null>(null);
  const [avatarUrl, setAvatarUrl] = useState("");
  const avatarUrlRef = useRef("");
  const [attempts, setAttempts] = useState<AccountAttempt[]>([]);
  const [locks, setLocks] = useState<Record<string, string>>({});
  const [activeAssessment, setActiveAssessment] = useState<CurrentAssessment | null>(null);
  const [activeAssessmentError, setActiveAssessmentError] = useState("");
  const [certificate, setCertificate] = useState<VerifiedCertificate | null>(null);
  const [certificateError, setCertificateError] = useState("");
  const [loading, setLoading] = useState(true);
  const [accountError, setAccountError] = useState("");
  const [historyError, setHistoryError] = useState("");
  const [status, setStatus] = useState("");
  const [nameFeedback, setNameFeedback] = useState<AccountFormFeedback>(null);
  const [passwordFeedback, setPasswordFeedback] = useState<AccountFormFeedback>(null);
  const [kycFeedback, setKycFeedback] = useState("");
  const [busy, setBusy] = useState<Partial<Record<BusyAction, boolean>>>({});
  const initialLoadRef = useRef<Promise<InitialLoad> | null>(null);

  const setAvatarSource = useCallback((source: string) => {
    const previous = avatarUrlRef.current;
    if (previous.startsWith("blob:") && previous !== source) URL.revokeObjectURL(previous);
    avatarUrlRef.current = source;
    setAvatarUrl(source);
  }, []);

  const applyUser = useCallback((payload: Profile) => {
    saveProfile(payload);
    setUser(payload);
    setDraft(draftFromProfile(payload));
  }, []);

  const updateCardDraft = useCallback(<K extends keyof PublicCardDraft>(key: K, value: PublicCardDraft[K]) => {
    setDraft((current) => current ? { ...current, card: { ...current.card, [key]: value } } : current);
  }, []);

  const refreshHistory = useCallback(async () => {
    try {
      const payload = await listAssessments();
      const error = payloadError(payload);
      if (error) {
        setHistoryError(error);
        return false;
      }
      const result = payload as AssessmentsPayload;
      setAttempts(result.attempts || []);
      setLocks(result.locks || {});
      setHistoryError("");
      return true;
    } catch (error) {
      setHistoryError(errorMessage(error, "Não foi possível carregar o histórico de provas."));
      return false;
    }
  }, []);

  useEffect(() => {
    let active = true;
    if (!accessToken()) {
      window.location.href = loginUrl("/conta");
      return () => {
        active = false;
      };
    }

    if (!initialLoadRef.current) {
      initialLoadRef.current = (async () => {
        let profile = currentUser();
        let accountError = "";
        let attempts: AccountAttempt[] = [];
        let locks: Record<string, string> = {};
        let historyError = "";
        let avatarBlob: Blob | null = null;
        let avatarError = "";
        let activeAssessment: CurrentAssessment | null = null;
        let activeAssessmentError = "";
        let certificate: VerifiedCertificate | null = null;
        let certificateError = "";

        const [profileResult, historyResult, currentResult] = await Promise.allSettled([
          fetchMe(),
          listAssessments(),
          currentAssessment(),
        ]);
        if (profileResult.status === "fulfilled") {
          const error = payloadError(profileResult.value);
          if (error) accountError = error;
          else profile = profileResult.value as Profile;
        } else {
          accountError = errorMessage(profileResult.reason, "Não foi possível carregar os dados da conta.");
        }

        if (historyResult.status === "fulfilled") {
          const error = payloadError(historyResult.value);
          if (error) historyError = error;
          else {
            const result = historyResult.value as AssessmentsPayload;
            attempts = result.attempts || [];
            locks = result.locks || {};
          }
        } else {
          historyError = errorMessage(historyResult.reason, "Não foi possível carregar o histórico de provas.");
        }

        if (currentResult.status === "fulfilled") {
          const error = payloadError(currentResult.value);
          if (error) activeAssessmentError = error;
          else {
            const result = currentResult.value as CurrentAssessment;
            if (result.quizId) activeAssessment = result;
          }
        } else {
          activeAssessmentError = errorMessage(currentResult.reason, "Não foi possível verificar a avaliação em andamento.");
        }
        if (!activeAssessment) {
          const historyActive = attempts.find((item) => item.status === "in_progress");
          if (historyActive) activeAssessment = { quizId: historyActive.quiz_id, phase: "quiz" };
        }

        const certificateId = attempts.find((item) => item.status === "completed" && item.certificate_id)?.certificate_id;
        if (certificateId) {
          try {
            const result = await verifyCertificate(certificateId);
            const error = payloadError(result);
            if (error) certificateError = error;
            else {
              const verified = result as Omit<VerifiedCertificate, "id">;
              if (verified.valid && verified.payload) certificate = { ...verified, id: certificateId };
              else certificateError = "Não foi possível confirmar a validade do certificado.";
            }
          } catch (error) {
            certificateError = errorMessage(error, "Não foi possível carregar o certificado.");
          }
        }

        if (profile?.card?.has_avatar) {
          try {
            const file = await readPrivateFile("/api/v1/me/avatar");
            if (file.blob) avatarBlob = file.blob;
            else avatarError = file.error;
          } catch (error) {
            avatarError = errorMessage(error, "Não foi possível carregar a foto da conta.");
          }
        }
        return {
          profile,
          accountError,
          attempts,
          locks,
          historyError,
          avatarBlob,
          avatarError,
          currentAssessment: activeAssessment,
          currentAssessmentError: activeAssessmentError,
          certificate,
          certificateError,
        };
      })();
    }

    void initialLoadRef.current
      .then((result) => {
        if (!active) return;
        if (result.profile) applyUser(result.profile);
        setAccountError(result.accountError);
        setAttempts(result.attempts);
        setLocks(result.locks);
        setHistoryError(result.historyError);
        setActiveAssessment(result.currentAssessment);
        setActiveAssessmentError(result.currentAssessmentError);
        setCertificate(result.certificate);
        setCertificateError(result.certificateError);
        if (result.avatarBlob) setAvatarSource(URL.createObjectURL(result.avatarBlob));
        if (result.avatarError) setStatus(result.avatarError);
      })
      .catch((error) => {
        if (active) setAccountError(errorMessage(error, "Não foi possível carregar os dados da conta."));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      if (avatarUrlRef.current.startsWith("blob:")) URL.revokeObjectURL(avatarUrlRef.current);
      avatarUrlRef.current = "";
    };
  }, [applyUser, setAvatarSource]);

  const runAction = useCallback(async <T,>(key: BusyAction, action: () => Promise<T>, fallback: string): Promise<T | null> => {
    setBusy((current) => ({ ...current, [key]: true }));
    setStatus("");
    try {
      const result = await action();
      const error = payloadError(result);
      if (error) {
        setStatus(error);
        return null;
      }
      return result;
    } catch (error) {
      setStatus(errorMessage(error, fallback));
      return null;
    } finally {
      setBusy((current) => ({ ...current, [key]: false }));
    }
  }, []);

  const saveName = useCallback(async () => {
    if (!draft) return false;
    setBusy((current) => ({ ...current, name: true }));
    setNameFeedback(null);
    setStatus("");
    try {
      const payload = await updateMe(draft.fullName);
      const error = payloadError(payload);
      if (error) {
        setNameFeedback({ type: "error", message: error });
        return false;
      }
      applyUser(payload as Profile);
      setNameFeedback({ type: "success", message: "Dados atualizados." });
      return true;
    } catch (error) {
      setNameFeedback({ type: "error", message: errorMessage(error, "Não foi possível salvar os dados.") });
      return false;
    } finally {
      setBusy((current) => ({ ...current, name: false }));
    }
  }, [applyUser, draft]);

  const savePassword = useCallback(async (currentPassword: string, newPassword: string) => {
    setBusy((current) => ({ ...current, password: true }));
    setPasswordFeedback(null);
    setStatus("");
    try {
      const payload = await updatePassword(currentPassword, newPassword);
      const error = payloadError(payload);
      if (error) {
        setPasswordFeedback({ type: "error", message: error });
        return false;
      }
      const result = payload as { tokens?: { access_token: string; refresh_token: string } };
      if (result.tokens) saveSession(result.tokens);
      setPasswordFeedback({ type: "success", message: "Senha atualizada." });
      return true;
    } catch (error) {
      setPasswordFeedback({ type: "error", message: errorMessage(error, "Não foi possível atualizar a senha.") });
      return false;
    } finally {
      setBusy((current) => ({ ...current, password: false }));
    }
  }, []);

  const savePublicProfile = useCallback(async () => {
    if (!draft) return;
    const payload = await runAction("card", () => updateCard(draft.card), "Não foi possível salvar o perfil.");
    if (!payload) return;
    const profile = payload as Profile;
    applyUser(profile);
    setStatus(profile.card?.is_public ? "Perfil público atualizado." : "Cartão salvo. O perfil continua privado.");
  }, [applyUser, draft, runAction]);

  const saveAvatar = useCallback(async (file: File) => {
    if (file.size > 2 * 1024 * 1024) {
      setStatus("A foto pode ter no máximo 2 MB.");
      return;
    }
    const payload = await runAction("avatar", () => uploadAvatar(file), "Não foi possível enviar a foto.");
    if (!payload) return;
    applyUser(payload as Profile);
    setAvatarSource(URL.createObjectURL(file));
    setStatus("Foto atualizada.");
  }, [applyUser, runAction, setAvatarSource]);

  const removeAvatar = useCallback(async () => {
    const payload = await runAction("avatar", deleteAvatar, "Não foi possível remover a foto.");
    if (!payload) return;
    applyUser(payload as Profile);
    setAvatarSource("");
    setStatus("Foto removida.");
  }, [applyUser, runAction, setAvatarSource]);

  const saveCv = useCallback(async (file: File) => {
    if (file.size > 5 * 1024 * 1024) {
      setStatus("O PDF pode ter no máximo 5 MB.");
      return;
    }
    const payload = await runAction("cv", () => uploadCv(file), "Não foi possível enviar o currículo.");
    if (!payload) return;
    applyUser(payload as Profile);
    setStatus("Currículo enviado.");
  }, [applyUser, runAction]);

  const removeCv = useCallback(async () => {
    const payload = await runAction("cv", deleteCv, "Não foi possível remover o currículo.");
    if (!payload) return;
    applyUser(payload as Profile);
    setStatus("Currículo removido.");
  }, [applyUser, runAction]);

  const downloadCv = useCallback(async () => {
    const result = await runAction("cvDownload", () => readPrivateFile("/api/v1/me/cv"), "Não foi possível baixar o currículo.");
    if (!result || !result.blob) return;
    const url = URL.createObjectURL(result.blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "curriculo.pdf";
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }, [runAction]);

  const copyLink = useCallback(async () => {
    const saved = user?.card?.slug || "";
    if (!saved || !user?.card?.is_public) {
      setStatus("Publique o perfil e salve antes de copiar o link.");
      return;
    }
    if (draft?.card.slug !== saved) {
      setStatus("Salve o endereço novo antes de copiar o link.");
      return;
    }
    const url = `${window.location.origin}/u/${saved}`;
    const result = await runAction("link", async () => {
      try {
        await navigator.clipboard.writeText(url);
        return { copied: true };
      } catch {
        return { copied: false };
      }
    }, "Não foi possível copiar o link.");
    if (result) setStatus(result.copied ? "Link copiado." : url);
  }, [draft?.card.slug, runAction, user]);

  const copyCertificateLink = useCallback(async (_certificateId: string, verificationUrl: string) => {
    const url = verificationUrl;
    const result = await runAction("link", async () => {
      try {
        await navigator.clipboard.writeText(url);
        return { copied: true };
      } catch {
        return { copied: false };
      }
    }, "Não foi possível copiar o link do certificado.");
    if (result) setStatus(result.copied ? "Link de verificação copiado." : url);
  }, [runAction]);

  const abandonAttempt = useCallback(async (attempt: AccountAttempt) => {
    if (!window.confirm("Desistir desta prova? Você pode começar outra trilha. O que já foi feito nesta tentativa não vira certificado.")) return;
    const payload = await runAction("abandon", () => abandonAssessment(attempt.quiz_id), "Não foi possível encerrar a prova.");
    if (!payload) return;
    setAttempts((current) => current.map((item) => item.quiz_id === attempt.quiz_id
      ? { ...item, status: "abandoned", finished_at: new Date().toISOString() }
      : item));
    setActiveAssessment(null);
    setStatus("Prova encerrada. Você já pode começar outra.");
    await refreshHistory();
  }, [refreshHistory, runAction]);

  const resumeAttempt = useCallback(async (attempt: AccountAttempt) => {
    const state = await runAction("resume", () => progress(attempt.quiz_id), "Não foi possível retomar a prova.");
    if (!state) return;
    const result = state as { token: string; phase?: string };
    rememberExam(attempt.quiz_id, result.token, attempt.track);
    window.location.href = examPath(result.phase || "quiz", attempt.quiz_id, attempt.track);
  }, [runAction]);

  const retryHistory = useCallback(async () => {
    setBusy((current) => ({ ...current, history: true }));
    try {
      const loaded = await refreshHistory();
      if (!loaded) setStatus("Não foi possível carregar o histórico de provas.");
    } finally {
      setBusy((current) => ({ ...current, history: false }));
    }
  }, [refreshHistory]);

  const refreshKycStatus = useCallback(async () => {
    setBusy((current) => ({ ...current, kycRefresh: true }));
    setKycFeedback("");
    try {
      const payload = await fetchMe();
      const error = payloadError(payload);
      if (error) {
        setKycFeedback("Não foi possível atualizar o status da verificação.");
        return null;
      }
      const profile = payload as Profile;
      saveProfile(profile);
      setUser(profile);
      return profile.kyc_status || (profile.kyc_verified ? "verified" : "unverified");
    } catch {
      setKycFeedback("Não foi possível atualizar o status da verificação.");
      return null;
    } finally {
      setBusy((current) => ({ ...current, kycRefresh: false }));
    }
  }, []);

  const startIdentityVerification = useCallback(async () => {
    setBusy((current) => ({ ...current, kyc: true }));
    setKycFeedback("");
    try {
      const payload = await startKycSession();
      const error = payloadError(payload);
      if (error) {
        if (error.includes("já foi verificada")) {
          await refreshKycStatus();
          setKycFeedback("Sua identidade já foi verificada.");
        } else if (error.includes("não está ativada")) {
          setKycFeedback("Verificação de identidade indisponível no momento.");
        } else {
          setKycFeedback("Não foi possível iniciar a verificação. Tente novamente.");
        }
        return;
      }
      const verificationUrl = typeof payload?.verification_url === "string" ? payload.verification_url : "";
      if (!verificationUrl) {
        setKycFeedback("Não foi possível iniciar a verificação. Tente novamente.");
        return;
      }
      window.location.assign(verificationUrl);
    } catch {
      setKycFeedback("Não foi possível iniciar a verificação. Tente novamente.");
    } finally {
      setBusy((current) => ({ ...current, kyc: false }));
    }
  }, [refreshKycStatus]);

  return {
    user,
    draft,
    avatarUrl,
    attempts,
    locks,
    activeAssessment,
    activeAssessmentError,
    certificate,
    certificateError,
    loading,
    accountError,
    historyError,
    status,
    nameFeedback,
    passwordFeedback,
    kycFeedback,
    busy,
    setStatus,
    setFullName: (fullName: string) => setDraft((current) => current ? { ...current, fullName } : current),
    updateCardDraft,
    saveName,
    savePassword,
    savePublicProfile,
    saveAvatar,
    removeAvatar,
    saveCv,
    removeCv,
    downloadCv,
    copyLink,
    copyCertificateLink,
    abandonAttempt,
    resumeAttempt,
    retryHistory,
    refreshKycStatus,
    startIdentityVerification,
  };
}
