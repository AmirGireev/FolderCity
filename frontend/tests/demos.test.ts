// Tests the demo loader and checks that the prepared demo files in public/demos are complete and consistent.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchDemoIndex, loadDemo, type DemoEntry } from "../src/demos/demos";
import { useCityStore } from "../src/city/store";
import type { CityModel } from "../src/types/cityModel";
import type { ScanResult } from "../src/types/scan";

const DEMOS = join(__dirname, "..", "public", "demos");
const readJson = <T>(name: string): T => JSON.parse(readFileSync(join(DEMOS, name), "utf-8")) as T;
const index = readJson<DemoEntry[]>("index.json");

afterEach(() => vi.unstubAllGlobals());

describe("demo files", () => {
  it("offers two demos with their source and license", () => {
    expect(index.map((entry) => entry.id)).toEqual(["dvpwa", "microblog"]);
    for (const entry of index) {
      expect(entry.source).toMatch(/^https:\/\/github\.com\//);
      expect(entry.license).toBe("MIT");
      expect(entry.city).toBe(`/demos/${entry.id}.city.json`);
      expect(entry.files).toBe(`/demos/${entry.id}.scan.json`);
    }
  });

  it.each(index.map((entry) => [entry.id]))("%s has a city that matches its scan", (id) => {
    const city = readJson<CityModel>(`${id}.city.json`);
    const scan = readJson<ScanResult>(`${id}.scan.json`);
    expect(city.schemaVersion).toBe("1.0");
    expect(city.nodes.some((node) => node.id === city.rootId)).toBe(true);
    const fileNodes = city.nodes.filter((node) => node.type === "file" || node.type === "empty_file").map((node) => node.id);
    expect(fileNodes.sort()).toEqual(scan.files.map((file) => file.path).sort());
    expect(city.architecture.length).toBeGreaterThan(0);
  });

  it("the insecure demo has real findings and the other one few", () => {
    expect(readJson<CityModel>("dvpwa.city.json").findings.some((f) => f.rule === "S608" && f.severity === "high")).toBe(true);
    expect(readJson<CityModel>("microblog.city.json").findings.filter((f) => f.severity === "high").length).toBeLessThanOrEqual(1);
  });

  it("holds no secrets or environment files", () => {
    for (const entry of index) {
      const scan = readJson<ScanResult>(`${entry.id}.scan.json`);
      expect(scan.files.some((file) => /(^|\/)\.env(\.|$)/.test(file.path))).toBe(false);
    }
  });
});

describe("demo loader", () => {
  it("loads the index and a demo with its file contents", async () => {
    const files: Record<string, unknown> = {
      "/demos/index.json": index,
      "/demos/dvpwa.city.json": readJson<CityModel>("dvpwa.city.json"),
      "/demos/dvpwa.scan.json": readJson<ScanResult>("dvpwa.scan.json"),
    };
    vi.stubGlobal("fetch", async (url: string) => ({ ok: url in files, status: url in files ? 200 : 404, json: async () => files[url] }));
    const entries = await fetchDemoIndex();
    const demo = await loadDemo(entries[0]);
    expect(demo.contents.get("sqli/dao/student.py")).toContain("INSERT INTO students");
    useCityStore.getState().setCity(demo.city, demo.contents, demo.scan);
    expect(useCityStore.getState().scan?.rootName).toBe("dvpwa");
  });

  it("reports a missing file clearly", async () => {
    vi.stubGlobal("fetch", async () => ({ ok: false, status: 404, json: async () => null }));
    await expect(fetchDemoIndex()).rejects.toThrow("Could not load /demos/index.json (404)");
  });
});
