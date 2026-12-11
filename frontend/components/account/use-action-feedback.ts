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

  const run = useCallback(async (
    action: () => Promise<string | null | void>,
    successMessage: string,
    fallbackMessage: string,
  ) => {
    clearTimer();
    setFeedback(null);

    try {
      const error = await action();
      if (typeof error === "string" && error) {
        setFeedback({ type: "error", message: error });
        return;
      }

      setFeedback({ type: "success", message: successMessage });
      timerRef.current = window.setTimeout(() => {
        setFeedback(null);
        timerRef.current = null;
      }, 2_000);
    } catch (error) {
      const message = error instanceof Error && error.message ? error.message : fallbackMessage;
      setFeedback({ type: "error", message });
    }
  }, [clearTimer]);

  return { feedback, run };
}
