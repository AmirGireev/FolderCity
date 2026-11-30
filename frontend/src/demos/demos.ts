// Loads the prepared demo cities (static JSON files) so a demo opens without the backend.
import type { CityModel } from "../types/cityModel";
import type { ScanResult } from "../types/scan";

export interface DemoEntry {
  id: string;
  title: string;
  description: string;
  languages: string;
  source: string;
  license: string;
  files: string;
  city: string;
}

export interface LoadedDemo {
  city: CityModel;
  scan: ScanResult;
  contents: Map<string, string | null>;
}

async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Could not load ${url} (${response.status}).`);
  return (await response.json()) as T;
}

export function fetchDemoIndex(): Promise<DemoEntry[]> {
  return getJson<DemoEntry[]>("/demos/index.json");
}

export async function loadDemo(entry: DemoEntry): Promise<LoadedDemo> {
  const [city, scan] = await Promise.all([getJson<CityModel>(entry.city), getJson<ScanResult>(entry.files)]);
  return { city, scan, contents: new Map(scan.files.map((file) => [file.path, file.content])) };
}
