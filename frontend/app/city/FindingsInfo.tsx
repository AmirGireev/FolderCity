// Inspector section with the lint and rule findings of a file and a jump to the flagged line.
"use client";

import { useMemo } from "react";
import { findingsByFile, isImportantRule, isThirdParty } from "../../src/city/findings";
import { useCityStore } from "../../src/city/store";

export function FindingsInfo({ fileId }: { fileId: string }) {
  const city = useCityStore((state) => state.city);
  const highlightLines = useCityStore((state) => state.highlightLines);
  const content = useCityStore((state) => state.contents.get(fileId));
  const thirdParty = isThirdParty(fileId, content);

  const findings = useMemo(() => (city ? findingsByFile(city.findings).get(fileId) ?? [] : []), [city, fileId]);

  return (
    <details className="findings-info" data-testid="findings-info">
      <summary>Lint and rule findings ({findings.length})</summary>
      {findings.length === 0 ? (
        <p className="none">None</p>
      ) : (
        <>
          <p className="note">Hints from a linter and simple rules, not proven bugs.</p>
          {thirdParty && <p className="note">This looks like third-party or minified code, so it is not marked red.</p>}
          <ul>
            {findings.map((finding) => (
              <li key={finding.id}>
                <span className={`sev ${finding.severity}`}>{finding.severity}</span>
                <button type="button" className="finding-link" onClick={() => highlightLines(fileId, finding.line, finding.line)}>
                  {finding.rule} · line {finding.line}
                </button>
                <span className="finding-message">{finding.message}</span>
                {!thirdParty && (!isImportantRule(finding.rule) || finding.severity === "low") && (
                  <small className="note"> {isImportantRule(finding.rule) ? "Low priority" : "Code cleanup"}, not marked red.</small>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </details>
  );
}
