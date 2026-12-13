"use client";

import { useEffect, useRef } from "react";
import { usePathname, useRouter } from "next/navigation";

const ROUTE_HISTORY_KEY = "ttp:internal-route-stack";

function isInternalPath(value: unknown): value is string {
  return typeof value === "string" && value.startsWith("/") && !value.startsWith("//");
}

function readRouteStack(): string[] {
  try {
    const stored: unknown = JSON.parse(sessionStorage.getItem(ROUTE_HISTORY_KEY) || "null");
    return Array.isArray(stored) ? stored.filter(isInternalPath) : [];
  } catch {
    return [];
  }
}

function writeRouteStack(stack: string[]) {
  try {
    sessionStorage.setItem(ROUTE_HISTORY_KEY, JSON.stringify(stack));
  } catch {
    // Sem armazenamento disponível, o botão volta para a página inicial.
  }
}

export function RouteHistoryTracker() {
  const pathname = usePathname();
  const routeStack = useRef<string[] | null>(null);

  useEffect(() => {
    if (!pathname) return;

    if (routeStack.current === null) {
      let stack = readRouteStack();
      try {
        const referrer = document.referrer ? new URL(document.referrer) : null;
        const internalReferrer = referrer?.origin === window.location.origin ? referrer.pathname : null;

        if (internalReferrer && internalReferrer !== pathname) {
          const sameRecordedVisit = stack.at(-1) === pathname && stack.at(-2) === internalReferrer;
          if (!sameRecordedVisit) {
            const referrerIndex = stack.lastIndexOf(internalReferrer);
            stack = referrerIndex >= 0 ? stack.slice(0, referrerIndex + 1) : [internalReferrer];
            stack.push(pathname);
          }
        } else {
          stack = [pathname];
        }
      } catch {
        stack = [pathname];
      }
      routeStack.current = stack;
      writeRouteStack(stack);
      return;
    }

    const currentStack = routeStack.current;
    const lastPath = currentStack[currentStack.length - 1];
    if (lastPath === pathname) return;

    if (currentStack.length > 1 && currentStack[currentStack.length - 2] === pathname) {
      currentStack.pop();
    } else {
      currentStack.push(pathname);
    }
    routeStack.current = currentStack;
    writeRouteStack(currentStack);
  }, [pathname]);

  return null;
}

export function useBackNavigation() {
  const pathname = usePathname();
  const router = useRouter();

  return function goBack() {
    let destination = "/";
    const stack = readRouteStack();
    const currentIndex = stack.lastIndexOf(pathname || "");
    if (currentIndex > 0) {
      const previousPath = stack[currentIndex - 1];
      if (isInternalPath(previousPath) && previousPath !== pathname) destination = previousPath;
    }
    router.push(destination);
  };
}

export function InternalBackButton() {
  const goBack = useBackNavigation();

  return (
    <button className="btn btn-line internal-back-button" type="button" onClick={goBack} aria-label="Voltar à página anterior">
      <span aria-hidden="true">←</span> Voltar
    </button>
  );
}
