// Talks to the backend: indexes a repo once and asks questions about it.
import { API_URL, errorDetail } from "../backend";
import { encodeScan } from "../scan/encode";
import type { Finding } from "../types/cityModel";
import type { ScanResult } from "../types/scan";

export interface Reference {
  file: string;
  startLine: number;
  endLine: number;
}

export interface IndexResponse {
  repoHash: string;
  chunks: number;
  cached: boolean;
  searchMode: "hybrid" | "keyword";
}

export interface AskResponse {
  answer: string;
  references: Reference[];
  mode: "ai" | "search";
  cached: boolean;
}

export interface AssistantStatus {
  ai: boolean;
  embeddings: boolean;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json" },
  });
  if (!response.ok) throw new ApiError(response.status, await errorDetail(response, `Error ${response.status}`));
  return (await response.json()) as T;
}

export const indexRepo = (scan: ScanResult, findings?: Finding[]) =>
  request<IndexResponse>("/index", { method: "POST", body: encodeScan(scan, findings) });

export const askQuestion = (repoHash: string, question: string) =>
  request<AskResponse>("/ask", { method: "POST", body: JSON.stringify({ repoHash, question }) });

export const fetchStatus = () => request<AssistantStatus>("/assistant/status");
