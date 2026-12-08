"use client";

import type { ClipboardEvent, DragEvent, KeyboardEvent, MouseEvent, ReactNode } from "react";

function blocked(event: { target: EventTarget | null }) {
  const node = event.target as HTMLElement | null;
  return !node?.closest(".copy-ok");
}

export function stopCopy(event: ClipboardEvent | DragEvent | MouseEvent) {
  if (blocked(event)) event.preventDefault();
}

export function stopCopyKey(event: KeyboardEvent) {
  if (!blocked(event)) return;
  if ((event.ctrlKey || event.metaKey) && ["c", "x", "u", "s", "p", "a"].includes(event.key.toLowerCase())) {
    event.preventDefault();
  }
}

export function NoCopy({
  children,
  className = "",
  as: Tag = "div",
  ...rest
}: {
  children: ReactNode;
  className?: string;
  as?: "div" | "section" | "main" | "aside";
  [key: string]: unknown;
}) {
  return (
    <Tag
      className={`no-copy ${className}`.trim()}
      onCopy={stopCopy}
      onCut={stopCopy}
      onPaste={stopCopy}
      onContextMenu={stopCopy}
      onDragStart={stopCopy}
      onKeyDown={stopCopyKey}
      {...rest}
    >
      {children}
    </Tag>
  );
}
