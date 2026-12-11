"use client";

import { useCallback, useRef, useState } from "react";
import { startKycSession } from "@/lib/api";

export type KycStartResult = "redirecting" | "already_verified" | "unavailable" | "error";

export function useKycStart() {
  const [starting, setStarting] = useState(false);
  const [feedback, setFeedback] = useState("");
  const startLock = useRef(false);

  const startIdentityVerification = useCallback(async (): Promise<KycStartResult> => {
    if (startLock.current) return "error";
    startLock.current = true;
    setStarting(true);
    setFeedback("");
    try {
      const payload = await startKycSession();
      if (payload?.error) {
        if (String(payload.error).includes("já foi verificada")) {
          setFeedback("Sua identidade já foi verificada.");
          return "already_verified";
        }
        if (String(payload.error).includes("não está ativada")) {
          setFeedback("Verificação de identidade indisponível no momento.");
          return "unavailable";
        }
        setFeedback("Não foi possível iniciar a verificação. Tente novamente.");
        return "error";
      }

      const verificationUrl = typeof payload?.verification_url === "string" ? payload.verification_url : "";
      if (!verificationUrl) {
        setFeedback("Não foi possível iniciar a verificação. Tente novamente.");
        return "error";
      }
      window.location.assign(verificationUrl);
      return "redirecting";
    } catch {
      setFeedback("Não foi possível iniciar a verificação. Tente novamente.");
      return "error";
    } finally {
      startLock.current = false;
      setStarting(false);
    }
  }, []);

  return { starting, feedback, setFeedback, startIdentityVerification };
}
