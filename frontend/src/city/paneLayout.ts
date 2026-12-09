// Pure rules for the resizable 3D pane: sizes stay in range and the code viewer moves beside the pane when there is room.
export const MIN_PANE_WIDTH = 280;
export const MIN_PANE_HEIGHT = 200;
export const MAX_PANE_HEIGHT = 2000;
export const MIN_CODE_WIDTH = 380;
export const PANE_GAP = 12;
const MIN_SPLIT_PANE_WIDTH = 520;
const FILL_SNAP = 16;

export function clampHeight(height: number): number {
  return Math.min(MAX_PANE_HEIGHT, Math.max(MIN_PANE_HEIGHT, Math.round(height)));
}

export function clampWidth(width: number, containerWidth: number): number | null {
  if (containerWidth <= 0) return null;
  if (width >= containerWidth - FILL_SNAP) return null;
  return Math.max(Math.min(MIN_PANE_WIDTH, containerWidth), Math.round(width));
}

export function effectiveWidth(width: number | null, containerWidth: number): number {
  if (width === null) return containerWidth;
  return Math.min(width, containerWidth);
}

export function autoSplitWidth(containerWidth: number): number | null {
  const codeWidth = Math.max(MIN_CODE_WIDTH, Math.round(containerWidth * 0.35));
  const paneWidth = containerWidth - PANE_GAP - codeWidth;
  return paneWidth >= MIN_SPLIT_PANE_WIDTH ? paneWidth : null;
}

export function codeBesidePane(width: number | null, containerWidth: number): boolean {
  if (width === null) return false;
  return containerWidth - effectiveWidth(width, containerWidth) - PANE_GAP >= MIN_CODE_WIDTH;
}

export const DEFAULT_SIDEBAR_WIDTH = 336;
export const MIN_SIDEBAR_WIDTH = 260;
export const MAX_SIDEBAR_WIDTH = 640;
export const DEFAULT_CODE_PANEL_WIDTH = 640;
export const MIN_CODE_PANEL_WIDTH = 320;
export const MIN_CODE_PANEL_HEIGHT = 160;
export const DEFAULT_ASSISTANT_WIDTH = 380;
export const DEFAULT_ASSISTANT_HEIGHT = 320;
export const MIN_ASSISTANT_WIDTH = 260;
export const MIN_ASSISTANT_HEIGHT = 180;
export const ASSISTANT_MARGIN = 12;
export const ASSISTANT_TOP_RESERVE = 56;

function between(value: number, min: number, max: number): number {
  return Math.round(Math.min(Math.max(value, min), Math.max(min, max)));
}

export function clampSidebarWidth(width: number, availableWidth: number): number {
  return between(width, MIN_SIDEBAR_WIDTH, Math.min(MAX_SIDEBAR_WIDTH, availableWidth * 0.6));
}

export function clampCodePanelWidth(width: number, availableWidth: number): number {
  return between(width, MIN_CODE_PANEL_WIDTH, availableWidth);
}

export function clampCodePanelHeight(height: number): number {
  return between(height, MIN_CODE_PANEL_HEIGHT, MAX_PANE_HEIGHT);
}

export function clampAssistantSize(width: number, height: number, paneWidth: number, paneHeight: number): { width: number; height: number } {
  return {
    width: between(width, MIN_ASSISTANT_WIDTH, paneWidth - 2 * ASSISTANT_MARGIN),
    height: between(height, MIN_ASSISTANT_HEIGHT, paneHeight - ASSISTANT_MARGIN - ASSISTANT_TOP_RESERVE),
  };
}
