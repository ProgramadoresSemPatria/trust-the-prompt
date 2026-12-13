"use client";

import { useEffect, useRef } from "react";
import { usePathname, useRouter } from "next/navigation";

const ROUTE_HISTORY_KEY = "ttp:last-internal-route";

type RouteHistoryEntry = { from: string; to: string };

export function RouteHistoryTracker() {
  const pathname = usePathname();
  const lastPath = useRef<string | null>(null);

  useEffect(() => {
    if (!pathname) return;

    if (lastPath.current === null) {
      lastPath.current = pathname;
      try {
        const referrer = document.referrer ? new URL(document.referrer) : null;
        if (referrer?.origin === window.location.origin && referrer.pathname !== pathname) {
          sessionStorage.setItem(ROUTE_HISTORY_KEY, JSON.stringify({ from: referrer.pathname, to: pathname } satisfies RouteHistoryEntry));
        } else {
          sessionStorage.removeItem(ROUTE_HISTORY_KEY);
        }
      } catch {
        // Sem armazenamento disponível, o botão volta para a página inicial.
      }
      return;
    }

    if (lastPath.current === pathname) return;
    const entry: RouteHistoryEntry = { from: lastPath.current, to: pathname };
    lastPath.current = pathname;
    try {
      sessionStorage.setItem(ROUTE_HISTORY_KEY, JSON.stringify(entry));
    } catch {
      // Sem armazenamento disponível, o botão volta para a página inicial.
    }
  }, [pathname]);

  return null;
}

export function InternalBackButton() {
  const pathname = usePathname();
  const router = useRouter();

  function goBack() {
    let destination = "/";
    try {
      const stored = sessionStorage.getItem(ROUTE_HISTORY_KEY);
      const entry = stored ? JSON.parse(stored) as Partial<RouteHistoryEntry> : null;
      if (
        entry?.to === pathname &&
        typeof entry.from === "string" &&
        entry.from.startsWith("/") &&
        !entry.from.startsWith("//") &&
        entry.from !== pathname
      ) {
        destination = entry.from;
      }
    } catch {
      destination = "/";
    }
    router.push(destination);
  }

  return (
    <button className="btn btn-line internal-back-button" type="button" onClick={goBack} aria-label="Voltar à página anterior">
      <span aria-hidden="true">←</span> Voltar
    </button>
  );
}
