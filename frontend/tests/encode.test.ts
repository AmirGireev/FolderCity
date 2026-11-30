// Tests that a scan wrapped for sending can be read back unchanged, including umlauts and large files.
import { describe, expect, it } from "vitest";
import { encodeScan } from "../src/scan/encode";
import type { ScanResult } from "../src/types/scan";

function decode(body: string): unknown {
  const { encoded } = JSON.parse(body) as { encoded: string };
  return JSON.parse(Buffer.from(encoded, "base64").toString("utf-8"));
}

const scan = (content: string): ScanResult => ({
  schemaVersion: "1.0",
  rootName: "demo",
  directories: [],
  emptyDirectories: [],
  truncated: false,
  files: [{ path: "a.py", size: content.length, content, omitted: null, isEmpty: false }],
});

describe("encodeScan", () => {
  it("wraps the scan so that code patterns are not visible in the request", () => {
    const body = encodeScan(scan("q = 'SELECT * FROM users WHERE id = 1 OR 1=1'  # os.system(x) <script>"));
    expect(Object.keys(JSON.parse(body))).toEqual(["encoded"]);
    expect(body).not.toContain("SELECT");
    expect(body).not.toContain("<script>");
  });

  it("can be read back unchanged, also with umlauts, emoji and a big file", () => {
    for (const content of ["ä ö ü ß € 🏙️", "x".repeat(300_000), ""]) {
      expect(decode(encodeScan(scan(content)))).toEqual(scan(content));
    }
  });
});
