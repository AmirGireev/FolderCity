// Tests finding helpers and colors, the blink helper, third-party detection and the findings layer.
import { describe, expect, it } from "vitest";
import { BLINK_SPEED, HOVER_LIGHTEN, blinkAmount } from "../src/city/blink";
import { lighten } from "../src/city/colors";
import {
  SEVERITY_COLOR,
  countBySeverity,
  isImportantRule,
  isThirdParty,
  markedFindings,
  findingsByFile,
  severityByFile,
  severityUnder,
  worseOf,
} from "../src/city/findings";
import { LAYER_DEFINITIONS } from "../src/city/layers";
import { useCityStore } from "../src/city/store";
import { childrenByParent } from "../src/city/tree";
import type { CityModel, CityNode, Finding, NodeType, Severity } from "../src/types/cityModel";

function node(id: string, type: NodeType, parentId: string | null, metrics: CityNode["metrics"] = {}): CityNode {
  return {
    id, path: id === "root" ? "" : id, name: id.split("/").pop() ?? id, type, parentId,
    dimensions: { position: { x: 0, y: 0, z: 0 }, width: 1, depth: 1, height: 1 }, metrics,
  }; // prettier-ignore
}

const finding = (fileId: string, line: number, severity: Severity, rule = "S105"): Finding => ({
  id: `ruff:${rule}@${fileId}:${line}`, fileId, line, rule, message: "m", severity, source: "ruff",
}); // prettier-ignore

const findings = [finding("a/x.py", 9, "low", "F401"), finding("a/x.py", 3, "high"), finding("a/y.py", 2, "medium", "B006"), finding("b/z.ts", 1, "low", "FC002")];

const nodes: CityNode[] = [
  node("root", "folder", null),
  node("a", "folder", "root"),
  node("a/x.py", "file", "a"),
  node("a/y.py", "file", "a"),
  node("b", "folder", "root"),
  node("b/z.ts", "file", "b"),
  node("c", "folder", "root"),
];
const city: CityModel = { schemaVersion: "1.0", rootId: "root", nodes, edges: [], architecture: [], symbols: [], findings };

describe("finding helpers", () => {
  it("picks the worse of two severities", () => {
    expect(worseOf("low", "high")).toBe("high");
    expect(worseOf("medium", "low")).toBe("medium");
    expect(worseOf(null, "low")).toBe("low");
    expect(worseOf("high", null)).toBe("high");
    expect(worseOf(null, null)).toBeNull();
  });

  it("finds the worst severity per file", () => {
    expect(Object.fromEntries(severityByFile(findings))).toEqual({ "a/x.py": "high", "a/y.py": "medium", "b/z.ts": "low" });
  });

  it("lists findings of a file with the worst first", () => {
    expect(findingsByFile(findings).get("a/x.py")!.map((f) => f.line)).toEqual([3, 9]);
    expect(findingsByFile(findings).get("nope")).toBeUndefined();
  });

  it("finds the worst severity below a folder", () => {
    const children = childrenByParent(nodes);
    const bySeverity = severityByFile(findings);
    expect(severityUnder("a", children, bySeverity)).toBe("high");
    expect(severityUnder("root", children, bySeverity)).toBe("high");
    expect(severityUnder("b", children, bySeverity)).toBe("low");
    expect(severityUnder("c", children, bySeverity)).toBeNull();
  });

  it("uses three different red tones for the severities", () => {
    expect(new Set(Object.values(SEVERITY_COLOR)).size).toBe(3);
    for (const color of Object.values(SEVERITY_COLOR)) {
      const [r, g, b] = [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));
      expect(r).toBeGreaterThan(g * 2);
      expect(r).toBeGreaterThan(b * 2);
    }
  });

  it("blinks between 0 and 1 and lightens colors without turning them white", () => {
    for (let t = 0; t < 10; t += 0.05) {
      expect(blinkAmount(t * BLINK_SPEED)).toBeGreaterThanOrEqual(0);
      expect(blinkAmount(t * BLINK_SPEED)).toBeLessThanOrEqual(1);
    }
    expect(Math.max(...Array.from({ length: 400 }, (_, i) => blinkAmount(i / 10)))).toBeGreaterThan(0.99);
    expect(Math.min(...Array.from({ length: 400 }, (_, i) => blinkAmount(i / 10)))).toBeLessThan(0.01);
    const base = lighten("#3b82c4", 0);
    const hover = lighten("#3b82c4", HOVER_LIGHTEN);
    expect(hover.r).toBeGreaterThan(base.r);
    expect(hover.getHexString()).not.toBe("ffffff");
  });

  it("counts findings per severity", () => {
    expect(countBySeverity(findings)).toEqual({ low: 2, medium: 1, high: 1 });
    expect(countBySeverity([])).toEqual({ low: 0, medium: 0, high: 0 });
  });

  it("turns the findings layer on when there is data", () => {
    const definition = (key: string) => LAYER_DEFINITIONS.find((l) => l.key === key)!;
    expect(definition("errors").hasData!(city)).toBe(true);
    expect(definition("errors").hasData!({ ...city, findings: [] })).toBe(false);
    expect(LAYER_DEFINITIONS.some((l) => (l.key as string) === "complexity")).toBe(false);
    expect(definition("errors").isAvailable(null)).toBe(true);
  });
});

describe("red marking and third-party code", () => {
  const long = "x".repeat(1500);

  it("marks only security and syntax findings red", () => {
    expect(["S608", "FC001", "FC004", "E902", "invalid-syntax"].every(isImportantRule)).toBe(true);
    expect(["F821", "F401", "B006", "F841"].some(isImportantRule)).toBe(false);
  });

  it("recognises minified files, vendor folders and static scripts", () => {
    expect(isThirdParty("a/jquery.min.js")).toBe(true);
    expect(isThirdParty("sqli/static/js/materialize.js")).toBe(true);
    expect(isThirdParty("vendor/lib.ts")).toBe(true);
    expect(isThirdParty("src/app.js", long)).toBe(true);
    expect(isThirdParty("src/app.js", "const a = 1;\n")).toBe(false);
    expect(isThirdParty("static/tool.py", long)).toBe(false);
  });

  it("keeps only the findings that should be red", () => {
    const list = [finding("src/a.py", 1, "high", "S608"), finding("src/a.py", 2, "high", "F821"), finding("static/js/x.js", 3, "high", "FC002")];
    expect(markedFindings(list, new Map()).map((f) => f.rule)).toEqual(["S608"]);
    expect(markedFindings([finding("src/a.py", 1, "low", "S106")], new Map())).toEqual([]);
  });
});
