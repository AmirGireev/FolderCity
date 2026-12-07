// Decides the text, size and spot of a folder name on its platform: only the folder's own name, shortened to fit the width.
import type { CityNode } from "../types/cityModel";

export const NAME_STRIP_DEPTH = 2;
export const NAME_MAX_FONT_SIZE = 1.3;
export const NAME_MIN_FONT_SIZE = 0.5;
export const NAME_SIDE_MARGIN = 0.8;
const CHAR_WIDTH = 0.58;
const MIN_CHARS = 3;

export interface FolderNameLayout {
  text: string;
  fontSize: number;
  y: number;
  z: number;
}

export function fitName(name: string, availableWidth: number, fontSize: number): string | null {
  const capacity = Math.floor(availableWidth / (fontSize * CHAR_WIDTH));
  if (capacity >= name.length) return name;
  if (capacity < MIN_CHARS) return null;
  return name.slice(0, capacity - 1) + "…";
}

export function folderNameLayout(node: CityNode): FolderNameLayout | null {
  const { position, width, depth, height } = node.dimensions;
  const available = width - NAME_SIDE_MARGIN * 2;
  const name = node.name.trim();
  if (!name || available <= 0 || depth < NAME_STRIP_DEPTH) return null;
  const fontSize = Math.min(NAME_MAX_FONT_SIZE, Math.max(NAME_MIN_FONT_SIZE, available / Math.max(name.length, 1) / CHAR_WIDTH));
  const text = fitName(name, available, fontSize);
  if (!text) return null;
  return { text, fontSize, y: position.y + height, z: position.z + depth - NAME_STRIP_DEPTH / 2 };
}
