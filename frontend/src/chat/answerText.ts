// Splits an assistant answer into plain text and code tags, and links tags to the answer's file references.
import type { Reference } from "./api";

export type AnswerPart =
  | { kind: "text"; text: string }
  | { kind: "code"; text: string; reference?: Reference };

const CODE_SPAN = /`([^`\n]+)`/g;

export function findReference(name: string, references: Reference[]): Reference | undefined {
  const exact = references.find((reference) => reference.file === name);
  if (exact) return exact;
  const partial = references.filter((reference) => reference.file.endsWith(`/${name}`));
  return partial.length > 0 && partial.every((reference) => reference.file === partial[0].file) ? partial[0] : undefined;
}

export function splitAnswer(text: string, references: Reference[]): AnswerPart[] {
  const parts: AnswerPart[] = [];
  const pushText = (value: string) => {
    const clean = value.replace(/`+/g, "");
    if (clean) parts.push({ kind: "text", text: clean });
  };
  let last = 0;
  for (const match of text.matchAll(CODE_SPAN)) {
    pushText(text.slice(last, match.index));
    const name = match[1].trim();
    if (name) parts.push({ kind: "code", text: name, reference: findReference(name, references) });
    last = match.index + match[0].length;
  }
  pushText(text.slice(last));
  return parts;
}
