"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type Feedback = { type: "success" | "error"; message: string };

export function useActionFeedback() {
  const [feedback, setFeedback] = useState<Feedback | null>(null);
  const timerRef = useRef<number | null>(null);

  const clearTimer = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  useEffect(() => clearTimer, [clearTimer]);

  const clear = useCallback(() => {
    clearTimer();
    setFeedback(null);
  }, [clearTimer]);

  const showSuccess = useCallback((message: string) => {
    clearTimer();
    setFeedback({ type: "success", message });
    timerRef.current = window.setTimeout(() => {
      setFeedback(null);
      timerRef.current = null;
    }, 2_000);
  }, [clearTimer]);

  const run = useCallback(async (
    action: () => Promise<string | null | void>,
    successMessage: string,
    fallbackMessage: string,
  ) => {
    clear();

    try {
      const error = await action();
      if (typeof error === "string" && error) {
        setFeedback({ type: "error", message: error });
        return;
      }

      showSuccess(successMessage);
    } catch (error) {
      const message = error instanceof Error && error.message ? error.message : fallbackMessage;
      setFeedback({ type: "error", message });
    }
  }, [clear, showSuccess]);

  return { feedback, run, clear, showSuccess };
}
