// Picks colors for buildings (by file extension), platforms (by nesting level) and architecture, and lightens colors for hover and blinking.
import { Color } from "three";
import type { ArchitectureKind, CityNode } from "../types/cityModel";

const WHITE = new Color("#ffffff");

const EXTENSION_COLORS: Record<string, string> = {
  ".py": "#3b82c4",
  ".ts": "#2f74c0",
  ".tsx": "#38a3d6",
  ".js": "#e0b61f",
  ".jsx": "#e5c84a",
  ".json": "#8c8c8c",
  ".md": "#6aa84f",
  ".css": "#a855c7",
  ".html": "#e0662f",
  ".yml": "#c7587a",
  ".yaml": "#c7587a",
  ".sql": "#d98a2b",
  ".cs": "#2e9e4f",
  ".java": "#d9572b",
  ".c": "#5f6f8f",
  ".h": "#7d8aa8",
  ".cpp": "#c0407a",
  ".hpp": "#d46a9a",
  ".go": "#2ec4c9",
  ".rs": "#b5651d",
  ".php": "#7a86c8",
  ".rb": "#cc3344",
  ".kt": "#8f5fd6",
  ".swift": "#f0793a",
};

const FALLBACK_COLOR = "#9aa5b1";

export function hashedColor(text: string): string {
  let hash = 0;
  for (const char of text) hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  return `hsl(${hash % 360}, 45%, 55%)`;
}

export function colorForExtension(extension: string | undefined): string {
  if (!extension) return FALLBACK_COLOR;
  return EXTENSION_COLORS[extension] ?? hashedColor(extension);
}

export function platformColor(node: CityNode): string {
  const level = node.metrics.depth ?? (node.path === "" ? 0 : node.path.split("/").length);
  const lightness = Math.min(64, 18 + level * 8);
  return `hsl(215, 18%, ${lightness}%)`;
}

const ARCHITECTURE_COLORS: Record<ArchitectureKind, string> = {
  api: "#fbbf24",
  database: "#22d3ee",
  external: "#c084fc",
  server: "#2dd4bf",
};

export function architectureColor(kind: ArchitectureKind): string {
  return ARCHITECTURE_COLORS[kind];
}

export const DATA_PATH_COLOR = "#fde047";

export function lighten(color: string, amount: number): Color {
  return new Color(color).lerp(WHITE, amount);
}
