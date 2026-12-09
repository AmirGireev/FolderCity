// Shows the 3D city in a resizable pane, the code viewer beside or below it, and the sidebar.
"use client";

import dynamic from "next/dynamic";
import { useEffect, useRef, useState, type CSSProperties, type PointerEvent as ReactPointerEvent } from "react";
import { useLayoutStore } from "../../src/city/layoutStore";
import { autoSplitWidth, clampHeight, clampWidth, codeBesidePane, effectiveWidth } from "../../src/city/paneLayout";
import { useCityStore } from "../../src/city/store";
import { isFileNode } from "../../src/city/tree";
import { AssistantWindow } from "./AssistantWindow";
import { CodeViewer } from "./CodeViewer";
import { ScanSummary } from "./ScanSummary";
import { FullscreenBar } from "./FullscreenBar";
import { Sidebar } from "./Sidebar";

const CityScene = dynamic(() => import("./CityScene"), { ssr: false });

type DragMode = "x" | "y" | "xy";

export function CityView() {
  const city = useCityStore((state) => state.city);
  const hasCity = city !== null;
  const codeOpen = useCityStore((state) => {
    const node = state.selectedId ? state.nodesById.get(state.selectedId) : undefined;
    return state.showCodeOnClick && node !== undefined && isFileNode(node);
  });
  const sidebarHidden = useLayoutStore((state) => state.sidebarHidden);
  const sidebarWidth = useLayoutStore((state) => state.sidebarWidth);
  const workspace = useRef<HTMLDivElement>(null);
  const pane = useRef<HTMLDivElement>(null);
  const [showStats, setShowStats] = useState(false);
  const [containerWidth, setContainerWidth] = useState(0);
  const [width, setWidth] = useState<number | null>(null);
  const [height, setHeight] = useState(520);
  const [belowHeight, setBelowHeight] = useState(360);

  useEffect(() => {
    setShowStats(new URLSearchParams(window.location.search).has("stats"));
    setHeight(clampHeight(window.innerHeight * 0.55));
    setBelowHeight(Math.max(240, Math.round(window.innerHeight * 0.35)));
  }, []);

  useEffect(() => {
    const element = workspace.current;
    if (!element) return;
    const observer = new ResizeObserver((entries) => setContainerWidth(entries[0].contentRect.width));
    observer.observe(element);
    return () => observer.disconnect();
  }, [hasCity]);

  function startDrag(mode: DragMode) {
    return (event: ReactPointerEvent<HTMLDivElement>) => {
      event.preventDefault();
      const target = event.currentTarget;
      target.setPointerCapture(event.pointerId);
      const startX = event.clientX;
      const startY = event.clientY;
      const startWidth = pane.current?.getBoundingClientRect().width ?? containerWidth;
      const startHeight = height;
      const available = workspace.current?.getBoundingClientRect().width ?? containerWidth;

      const move = (moveEvent: PointerEvent) => {
        if (mode !== "y") setWidth(clampWidth(startWidth + moveEvent.clientX - startX, available));
        if (mode !== "x") setHeight(clampHeight(startHeight + moveEvent.clientY - startY));
      };
      const stop = () => {
        target.removeEventListener("pointermove", move);
        target.removeEventListener("pointerup", stop);
        target.removeEventListener("pointercancel", stop);
      };
      target.addEventListener("pointermove", move);
      target.addEventListener("pointerup", stop);
      target.addEventListener("pointercancel", stop);
    };
  }

  if (!hasCity) return null;

  const shownWidth = width ?? (codeOpen ? autoSplitWidth(containerWidth) : null);
  const beside = codeBesidePane(shownWidth, containerWidth);
  const paneWidth = shownWidth === null ? "100%" : `${effectiveWidth(shownWidth, containerWidth)}px`;
  const panelStyle = beside ? { flex: "1 1 0", minWidth: 0 } : { flex: "1 1 100%" };

  return (
    <div className="city-layout" data-testid="city-view" style={{ "--sidebar-offset": sidebarHidden ? "2.2rem" : `${sidebarWidth}px` } as CSSProperties}>
      <div className="city-main">
        <div className="city-workspace" ref={workspace}>
          <div className="city-pane" ref={pane} style={{ width: paneWidth, height }} data-testid="city-pane">
            <div className="city-canvas">
              <CityScene showStats={showStats} />
            </div>
            <div className="resize-handle right" role="separator" aria-label="Resize width" onPointerDown={startDrag("x")} />
            <div className="resize-handle bottom" role="separator" aria-label="Resize height" onPointerDown={startDrag("y")} />
            <div className="resize-handle corner" role="separator" aria-label="Resize" onPointerDown={startDrag("xy")} />
            <FullscreenBar />
            <AssistantWindow />
          </div>
          <ScanSummary style={panelStyle} />
          <CodeViewer height={beside ? height : belowHeight} style={panelStyle} />
        </div>
      </div>
      <Sidebar />
    </div>
  );
}
