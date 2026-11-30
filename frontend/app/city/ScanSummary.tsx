// Shows how much was scanned and the scan JSON where the code appears, until code is opened and again after it is closed.
"use client";

import { useMemo, type CSSProperties } from "react";
import { summarize } from "../../src/scan/summary";
import { useCityStore } from "../../src/city/store";

const PREVIEW_CHARS = 20000;

export function ScanSummary({ style }: { style?: CSSProperties }) {
  const scan = useCityStore((state) => state.scan);
  const codeOpened = useCityStore((state) => state.codeOpened);
  const json = useMemo(() => (scan ? JSON.stringify(scan, null, 2) : ""), [scan]);

  if (!scan || codeOpened) return null;
  const summary = summarize(scan);

  function download() {
    if (!scan) return;
    const blob = new Blob([JSON.stringify(scan, null, 2) + "\n"], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${scan.rootName}.scan.json`;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <section className="scan-summary" data-testid="scan-summary" style={style}>
      <h3>
        “{scan.rootName}” scanned: <strong>{summary.files}</strong> {summary.files === 1 ? "file" : "files"} in{" "}
        <strong>{summary.folders}</strong> {summary.folders === 1 ? "folder" : "folders"}
      </h3>
      <ul>
        <li>
          {summary.emptyFolders} empty {summary.emptyFolders === 1 ? "folder" : "folders"}
        </li>
        <li>
          {summary.emptyFiles} empty {summary.emptyFiles === 1 ? "file" : "files"}
        </li>
        <li>{summary.withoutContent} without content (images, binary files, too large)</li>
      </ul>
      {summary.truncated && (
        <p className="warning">Not everything was scanned: the limit is 600 files (and 50 folder levels).</p>
      )}
      <p className="hint">Click a building or a file in the tree to see its code here.</p>
      <button type="button" className="btn small" onClick={download}>
        Download JSON
      </button>
      <details>
        <summary>View JSON</summary>
        <pre>{json.length > PREVIEW_CHARS ? json.slice(0, PREVIEW_CHARS) + "\n… (shortened)" : json}</pre>
      </details>
    </section>
  );
}
