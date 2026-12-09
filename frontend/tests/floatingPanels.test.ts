// Tests the size rules and the saved state of the floating assistant window, sidebar and code viewer.
import { beforeEach, describe, expect, it } from "vitest";
import { useLayoutStore } from "../src/city/layoutStore";
import {
  ASSISTANT_MARGIN,
  ASSISTANT_TOP_RESERVE,
  DEFAULT_ASSISTANT_HEIGHT,
  DEFAULT_ASSISTANT_WIDTH,
  DEFAULT_SIDEBAR_WIDTH,
  MAX_SIDEBAR_WIDTH,
  MIN_ASSISTANT_HEIGHT,
  MIN_ASSISTANT_WIDTH,
  MIN_CODE_PANEL_HEIGHT,
  MIN_CODE_PANEL_WIDTH,
  MIN_SIDEBAR_WIDTH,
  clampAssistantSize,
  clampCodePanelHeight,
  clampCodePanelWidth,
  clampSidebarWidth,
} from "../src/city/paneLayout";

describe("assistant window size", () => {
  it("keeps the window at least the minimum size", () => {
    expect(clampAssistantSize(10, 10, 1200, 800)).toEqual({ width: MIN_ASSISTANT_WIDTH, height: MIN_ASSISTANT_HEIGHT });
  });

  it("keeps the window inside the 3D view with a margin and room for the top bar", () => {
    expect(clampAssistantSize(5000, 5000, 1000, 600)).toEqual({
      width: 1000 - 2 * ASSISTANT_MARGIN,
      height: 600 - ASSISTANT_MARGIN - ASSISTANT_TOP_RESERVE,
    });
  });

  it("does not shrink below the minimum even in a tiny view", () => {
    expect(clampAssistantSize(300, 300, 200, 150)).toEqual({ width: MIN_ASSISTANT_WIDTH, height: MIN_ASSISTANT_HEIGHT });
  });

  it("passes sizes in range through unchanged", () => {
    expect(clampAssistantSize(400, 300, 1200, 800)).toEqual({ width: 400, height: 300 });
  });
});

describe("sidebar and code viewer sizes", () => {
  it("limits the sidebar width to the minimum, the maximum and 60 percent of the window", () => {
    expect(clampSidebarWidth(10, 1600)).toBe(MIN_SIDEBAR_WIDTH);
    expect(clampSidebarWidth(5000, 3000)).toBe(MAX_SIDEBAR_WIDTH);
    expect(clampSidebarWidth(5000, 800)).toBe(480);
  });

  it("limits the code viewer width and height", () => {
    expect(clampCodePanelWidth(10, 1500)).toBe(MIN_CODE_PANEL_WIDTH);
    expect(clampCodePanelWidth(5000, 1500)).toBe(1500);
    expect(clampCodePanelHeight(10)).toBe(MIN_CODE_PANEL_HEIGHT);
    expect(clampCodePanelHeight(400.4)).toBe(400);
  });
});

describe("layout store", () => {
  beforeEach(() => useLayoutStore.getState().reset());

  it("starts with the assistant open, the sidebar shown and default sizes", () => {
    const state = useLayoutStore.getState();
    expect(state.assistantOpen).toBe(true);
    expect(state.assistantWidth).toBe(DEFAULT_ASSISTANT_WIDTH);
    expect(state.assistantHeight).toBe(DEFAULT_ASSISTANT_HEIGHT);
    expect(state.sidebarHidden).toBe(false);
    expect(state.sidebarWidth).toBe(DEFAULT_SIDEBAR_WIDTH);
    expect(state.codeMinimized).toBe(false);
    expect(state.codeHeight).toBeNull();
  });

  it("remembers minimizing, hiding and resizing", () => {
    const state = useLayoutStore.getState();
    state.setAssistantOpen(false);
    state.setAssistantSize(500, 400);
    state.setSidebarHidden(true);
    state.setSidebarWidth(420);
    state.setCodeMinimized(true);
    state.setCodeWidth(700);
    state.setCodeHeight(350);
    expect(useLayoutStore.getState()).toMatchObject({
      assistantOpen: false,
      assistantWidth: 500,
      assistantHeight: 400,
      sidebarHidden: true,
      sidebarWidth: 420,
      codeMinimized: true,
      codeWidth: 700,
      codeHeight: 350,
    });
  });

  it("resets everything to the defaults", () => {
    useLayoutStore.getState().setSidebarWidth(500);
    useLayoutStore.getState().reset();
    expect(useLayoutStore.getState().sidebarWidth).toBe(DEFAULT_SIDEBAR_WIDTH);
  });
});
