// Remembers how the floating panels look: assistant window, right sidebar and code viewer (open, minimized, sizes).
import { create } from "zustand";
import {
  DEFAULT_ASSISTANT_HEIGHT,
  DEFAULT_ASSISTANT_WIDTH,
  DEFAULT_CODE_PANEL_WIDTH,
  DEFAULT_SIDEBAR_WIDTH,
} from "./paneLayout";

interface LayoutState {
  assistantOpen: boolean;
  assistantWidth: number;
  assistantHeight: number;
  sidebarHidden: boolean;
  sidebarWidth: number;
  codeMinimized: boolean;
  codeWidth: number;
  codeHeight: number | null;
  setAssistantOpen: (open: boolean) => void;
  setAssistantSize: (width: number, height: number) => void;
  setSidebarHidden: (hidden: boolean) => void;
  setSidebarWidth: (width: number) => void;
  setCodeMinimized: (minimized: boolean) => void;
  setCodeWidth: (width: number) => void;
  setCodeHeight: (height: number | null) => void;
  reset: () => void;
}

const INITIAL = {
  assistantOpen: true,
  assistantWidth: DEFAULT_ASSISTANT_WIDTH,
  assistantHeight: DEFAULT_ASSISTANT_HEIGHT,
  sidebarHidden: false,
  sidebarWidth: DEFAULT_SIDEBAR_WIDTH,
  codeMinimized: false,
  codeWidth: DEFAULT_CODE_PANEL_WIDTH,
  codeHeight: null,
};

export const useLayoutStore = create<LayoutState>((set) => ({
  ...INITIAL,
  setAssistantOpen: (assistantOpen) => set({ assistantOpen }),
  setAssistantSize: (assistantWidth, assistantHeight) => set({ assistantWidth, assistantHeight }),
  setSidebarHidden: (sidebarHidden) => set({ sidebarHidden }),
  setSidebarWidth: (sidebarWidth) => set({ sidebarWidth }),
  setCodeMinimized: (codeMinimized) => set({ codeMinimized }),
  setCodeWidth: (codeWidth) => set({ codeWidth }),
  setCodeHeight: (codeHeight) => set({ codeHeight }),
  reset: () => set(INITIAL),
}));
