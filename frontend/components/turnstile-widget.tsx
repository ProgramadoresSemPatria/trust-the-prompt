"use client";

import Script from "next/script";
import { useCallback, useEffect, useRef, useState } from "react";

type TurnstileApi = {
  render: (
    container: HTMLElement,
    options: {
      sitekey: string;
      language: string;
      callback: (token: string) => void;
      "expired-callback": () => void;
      "error-callback": () => boolean | void;
    },
  ) => string;
  reset: (widgetId?: string) => void;
  remove: (widgetId: string) => void;
};

declare global {
  interface Window {
    turnstile?: TurnstileApi;
  }
}

type TurnstileWidgetProps = {
  siteKey: string;
  resetKey: number;
  onToken: (token: string) => void;
};

export function TurnstileWidget({ siteKey, resetKey, onToken }: TurnstileWidgetProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const widgetIdRef = useRef<string | null>(null);
  const previousResetKey = useRef(resetKey);
  const [widgetError, setWidgetError] = useState(false);

  const renderWidget = useCallback(() => {
    const turnstile = window.turnstile;
    const container = containerRef.current;
    if (!siteKey || !turnstile || !container || widgetIdRef.current) return;

    widgetIdRef.current = turnstile.render(container, {
      sitekey: siteKey,
      language: "pt-br",
      callback: (token) => {
        setWidgetError(false);
        onToken(token.length <= 2048 ? token : "");
      },
      "expired-callback": () => onToken(""),
      "error-callback": () => {
        setWidgetError(true);
        onToken("");
        return true;
      },
    });
  }, [onToken, siteKey]);

  useEffect(() => {
    renderWidget();
    return () => {
      const widgetId = widgetIdRef.current;
      if (widgetId && window.turnstile) window.turnstile.remove(widgetId);
      widgetIdRef.current = null;
      onToken("");
    };
  }, [onToken, renderWidget]);

  useEffect(() => {
    if (previousResetKey.current === resetKey) return;
    previousResetKey.current = resetKey;
    setWidgetError(false);
    onToken("");
    if (widgetIdRef.current && window.turnstile) {
      window.turnstile.reset(widgetIdRef.current);
    }
  }, [onToken, resetKey]);

  return (
    <div className="turnstile-wrap">
      {siteKey ? (
        <>
          <Script
            src="https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit"
            strategy="afterInteractive"
            onReady={renderWidget}
          />
          <div className="turnstile-slot" ref={containerRef} aria-label="Verificação de segurança" />
        </>
      ) : (
        <p className="turnstile-hint">A verificação de segurança não está configurada.</p>
      )}
      <p className="turnstile-hint">
        {widgetError
          ? "Não foi possível carregar a verificação de segurança. Atualize a página e tente novamente."
          : "Confirme que você não é um robô para continuar."}
      </p>
    </div>
  );
}
