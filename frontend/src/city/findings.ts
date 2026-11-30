// Helpers for lint and rule findings: worst severity per file or folder, finding colors and which files can be fixed.
import type { CityNode, Finding, Severity } from "../types/cityModel";

export const SEVERITY_RANK: Record<Severity, number> = { low: 1, medium: 2, high: 3 };

export const SEVERITY_COLOR: Record<Severity, string> = { low: "#f87171", medium: "#ef4444", high: "#dc2626" };

export const FIXABLE_STYLE_RULES = ["F401", "F811", "F821", "F841", "B006", "B007", "B904"];

export const FIXABLE_EXTENSIONS = [".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"];

export function worseOf(a: Severity | null, b: Severity | null): Severity | null {
  if (a === null) return b;
  if (b === null) return a;
  return SEVERITY_RANK[a] >= SEVERITY_RANK[b] ? a : b;
}

export function severityByFile(findings: Finding[]): Map<string, Severity> {
  const result = new Map<string, Severity>();
  for (const finding of findings) result.set(finding.fileId, worseOf(result.get(finding.fileId) ?? null, finding.severity)!);
  return result;
}

export function findingsByFile(findings: Finding[]): Map<string, Finding[]> {
  const result = new Map<string, Finding[]>();
  for (const finding of findings) result.set(finding.fileId, [...(result.get(finding.fileId) ?? []), finding]);
  for (const list of result.values()) {
    list.sort((a, b) => SEVERITY_RANK[b.severity] - SEVERITY_RANK[a.severity] || a.line - b.line || a.rule.localeCompare(b.rule));
  }
  return result;
}

export function severityUnder(
  folderId: string,
  children: Map<string, CityNode[]>,
  bySeverity: Map<string, Severity>,
): Severity | null {
  let worst: Severity | null = null;
  const stack = [...(children.get(folderId) ?? [])];
  while (stack.length > 0) {
    const node = stack.pop()!;
    worst = worseOf(worst, bySeverity.get(node.id) ?? null);
    stack.push(...(children.get(node.id) ?? []));
  }
  return worst;
}

export function canSuggestFix(finding: Pick<Finding, "fileId" | "rule">): boolean {
  const name = finding.fileId.toLowerCase();
  const isFixable = finding.rule.startsWith("S") || finding.rule.startsWith("FC") || FIXABLE_STYLE_RULES.includes(finding.rule);
  return isFixable &&FIXABLE_EXTENSIONS.some((extension) => name.endsWith(extension));
}

export function countBySeverity(findings: Finding[]): Record<Severity, number> {
  const counts: Record<Severity, number> = { low: 0, medium: 0, high: 0 };
  for (const finding of findings) counts[finding.severity] += 1;
  return counts;
}
