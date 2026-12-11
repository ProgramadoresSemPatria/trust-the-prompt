import type { KeyboardEvent } from "react";

type IndentResult = {
  value: string;
  selectionStart: number;
  selectionEnd: number;
  changed: boolean;
};

export function indentSizeFor(hint?: string): number {
  const normalized = (hint || "").trim().toLowerCase();
  if (
    normalized === "javascript" ||
    normalized === "typescript" ||
    normalized === "js" ||
    normalized === "ts" ||
    /\.(js|jsx|ts|tsx|mjs|cjs|json|html|css|scss|yml|yaml)$/.test(normalized)
  ) {
    return 2;
  }
  return 4;
}

export function applyCodeIndent(
  value: string,
  selectionStart: number,
  selectionEnd: number,
  options: { outdent: boolean; indentSize: number },
): IndentResult {
  const indent = " ".repeat(Math.max(1, options.indentSize));

  if (!options.outdent) {
    const selected = value.slice(selectionStart, selectionEnd);
    if (!selected.includes("\n")) {
      const nextValue = value.slice(0, selectionStart) + indent + value.slice(selectionEnd);
      const nextCursor = selectionStart + indent.length;
      return {
        value: nextValue,
        selectionStart: nextCursor,
        selectionEnd: nextCursor,
        changed: true,
      };
    }

    const lineStart = value.lastIndexOf("\n", Math.max(0, selectionStart) - 1) + 1;
    const effectiveEnd =
      selectionEnd > selectionStart && value[selectionEnd - 1] === "\n"
        ? selectionEnd - 1
        : selectionEnd;
    const nextNewline = value.indexOf("\n", effectiveEnd);
    const blockEnd = nextNewline === -1 ? value.length : nextNewline;
    const lines = value.slice(lineStart, blockEnd).split("\n");
    const indentedBlock = lines.map((line) => indent + line).join("\n");
    const nextValue = value.slice(0, lineStart) + indentedBlock + value.slice(blockEnd);
    return {
      value: nextValue,
      selectionStart: selectionStart + indent.length,
      selectionEnd: selectionEnd + indent.length * lines.length,
      changed: true,
    };
  }

  const lineStart = value.lastIndexOf("\n", Math.max(0, selectionStart) - 1) + 1;
  const effectiveEnd =
    selectionEnd > selectionStart && value[selectionEnd - 1] === "\n"
      ? selectionEnd - 1
      : selectionEnd;
  const nextNewline = value.indexOf("\n", effectiveEnd);
  const blockEnd = nextNewline === -1 ? value.length : nextNewline;
  const lines = value.slice(lineStart, blockEnd).split("\n");

  let firstRemoved = 0;
  let totalRemoved = 0;
  const outdentedLines = lines.map((line, index) => {
    let removed = 0;
    if (line.startsWith("\t")) {
      removed = 1;
    } else {
      while (removed < indent.length && line[removed] === " ") {
        removed += 1;
      }
    }
    if (index === 0) firstRemoved = removed;
    totalRemoved += removed;
    return removed > 0 ? line.slice(removed) : line;
  });

  if (totalRemoved === 0) {
    return { value, selectionStart, selectionEnd, changed: false };
  }

  const nextValue = value.slice(0, lineStart) + outdentedLines.join("\n") + value.slice(blockEnd);
  const nextStart = Math.max(lineStart, selectionStart - firstRemoved);
  const nextEnd = Math.max(nextStart, selectionEnd - totalRemoved);
  return {
    value: nextValue,
    selectionStart: nextStart,
    selectionEnd: nextEnd,
    changed: true,
  };
}

export function handleCodeTabKey(
  event: KeyboardEvent<HTMLTextAreaElement>,
  options: { value: string; hint?: string; onChange: (nextValue: string) => void },
): boolean {
  if (event.key !== "Tab" || event.ctrlKey || event.metaKey || event.altKey) {
    return false;
  }

  event.preventDefault();
  const target = event.currentTarget;
  const start = target.selectionStart ?? 0;
  const end = target.selectionEnd ?? start;
  const result = applyCodeIndent(options.value, start, end, {
    outdent: event.shiftKey,
    indentSize: indentSizeFor(options.hint),
  });

  if (!result.changed) {
    return true;
  }

  options.onChange(result.value);
  window.requestAnimationFrame(() => {
    target.setSelectionRange(result.selectionStart, result.selectionEnd);
  });
  return true;
}
