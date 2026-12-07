// Wraps a scan as base64 JSON for sending, so firewalls do not block sample code that looks like an attack.
import type { Finding } from "../types/cityModel";
import type { ScanResult } from "../types/scan";

const CHUNK = 0x8000;

export function encodeScan(scan: ScanResult, findings?: Finding[]): string {
  const bytes = new TextEncoder().encode(JSON.stringify(scan));
  let binary = "";
  for (let start = 0; start < bytes.length; start += CHUNK) {
    binary += String.fromCharCode(...bytes.subarray(start, start + CHUNK));
  }
  return JSON.stringify(findings && findings.length > 0 ? { encoded: btoa(binary), findings } : { encoded: btoa(binary) });
}
