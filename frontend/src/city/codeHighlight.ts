// CodeMirror extensions that mark a range of lines and the problem lines, plus helpers for ranges and languages.
import { javascript } from "@codemirror/lang-javascript";
import { python } from "@codemirror/lang-python";
import { json } from "@codemirror/lang-json";
import { markdown } from "@codemirror/lang-markdown";
import { css } from "@codemirror/lang-css";
import { html } from "@codemirror/lang-html";
import { java } from "@codemirror/lang-java";
import { cpp } from "@codemirror/lang-cpp";
import { StreamLanguage } from "@codemirror/language";
import { csharp } from "@codemirror/legacy-modes/mode/clike";
import { StateEffect, StateField, Text, type Extension } from "@codemirror/state";
import { Decoration, EditorView, type DecorationSet } from "@codemirror/view";
import type { Severity } from "../types/cityModel";
import { worseOf } from "./findings";

export interface LineRange {
  startLine: number;
  endLine: number;
}

export const setHighlight = StateEffect.define<LineRange | null>();

export function clampRange(startLine: number, endLine: number, lineCount: number): LineRange | null {
  if (lineCount < 1 || !Number.isFinite(startLine) || !Number.isFinite(endLine)) return null;
  const low = Math.min(startLine, endLine);
  const high = Math.max(startLine, endLine);
  if (high < 1 || low > lineCount) return null;
  return { startLine: Math.max(1, Math.floor(low)), endLine: Math.min(lineCount, Math.floor(high)) };
}

export function lineDecorations(doc: Text, range: LineRange): DecorationSet {
  const clamped = clampRange(range.startLine, range.endLine, doc.lines);
  if (!clamped) return Decoration.none;
  const mark = Decoration.line({ class: "cm-highlighted-line" });
  const ranges = [];
  for (let line = clamped.startLine; line <= clamped.endLine; line++) ranges.push(mark.range(doc.line(line).from));
  return Decoration.set(ranges);
}

export interface ProblemLine {
  line: number;
  severity: Severity;
}

export function problemDecorations(doc: Text, problems: ProblemLine[]): DecorationSet {
  const worst = new Map<number, Severity>();
  for (const { line, severity } of problems) {
    if (!Number.isInteger(line) || line < 1 || line > doc.lines) continue;
    worst.set(line, worseOf(worst.get(line) ?? null, severity)!);
  }
  const ranges = [...worst.entries()]
    .sort((a, b) => a[0] - b[0])
    .map(([line, severity]) => Decoration.line({ class: `cm-problem-line cm-problem-${severity}` }).range(doc.line(line).from));
  return Decoration.set(ranges);
}

export function problemExtension(content: string, problems: ProblemLine[]): Extension {
  return EditorView.decorations.of(problemDecorations(Text.of(content.split("\n")), problems));
}

export const highlightField = StateField.define<DecorationSet>({
  create: () => Decoration.none,
  update(value, transaction) {
    let next = value.map(transaction.changes);
    for (const effect of transaction.effects) {
      if (effect.is(setHighlight)) next = effect.value ? lineDecorations(transaction.state.doc, effect.value) : Decoration.none;
    }
    return next;
  },
  provide: (field) => EditorView.decorations.from(field),
});

export function languageNameFor(path: string): string {
  const name = path.slice(path.lastIndexOf("/") + 1).toLowerCase();
  const dot = name.lastIndexOf(".");
  const extension = dot > 0 ? name.slice(dot) : "";
  const names: Record<string, string> = {
    ".py": "python", ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript", ".jsx": "jsx",
    ".ts": "typescript", ".mts": "typescript", ".cts": "typescript", ".tsx": "tsx",
    ".json": "json", ".md": "markdown", ".css": "css", ".html": "html",
    ".cs": "csharp", ".java": "java", ".c": "c", ".h": "cpp", ".cc": "cpp", ".cpp": "cpp", ".cxx": "cpp",
    ".hh": "cpp", ".hpp": "cpp", ".hxx": "cpp",
  }; // prettier-ignore
  return names[extension] ?? "text";
}

export function languageExtension(path: string): Extension {
  switch (languageNameFor(path)) {
    case "python": return python();
    case "javascript": return javascript();
    case "jsx": return javascript({ jsx: true });
    case "typescript": return javascript({ typescript: true });
    case "tsx": return javascript({ typescript: true, jsx: true });
    case "json": return json();
    case "markdown": return markdown();
    case "css": return css();
    case "html": return html();
    case "csharp": return StreamLanguage.define(csharp);
    case "java": return java();
    case "c":
    case "cpp": return cpp();
    default: return [];
  }
}
