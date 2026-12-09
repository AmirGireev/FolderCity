// A floating assistant window at the bottom left of the 3D view that can be minimized and resized, also in fullscreen.
"use client";

import { useRef, type PointerEvent as ReactPointerEvent } from "react";
import { trackDrag } from "../../src/city/drag";
import { useLayoutStore } from "../../src/city/layoutStore";
import { clampAssistantSize } from "../../src/city/paneLayout";
import { ChatPanel } from "./ChatPanel";

export function AssistantWindow() {
  const open = useLayoutStore((state) => state.assistantOpen);
  const width = useLayoutStore((state) => state.assistantWidth);
  const height = useLayoutStore((state) => state.assistantHeight);
  const setOpen = useLayoutStore((state) => state.setAssistantOpen);
  const setSize = useLayoutStore((state) => state.setAssistantSize);
  const frame = useRef<HTMLElement>(null);

  function startResize(event: ReactPointerEvent<HTMLDivElement>) {
    const element = frame.current;
    const pane = element?.offsetParent;
    if (!element || !pane) return;
    const startWidth = element.offsetWidth;
    const startHeight = element.offsetHeight;
    const bounds = pane.getBoundingClientRect();
    trackDrag(event, (dx, dy) => {
      const next = clampAssistantSize(startWidth + dx, startHeight - dy, bounds.width, bounds.height);
      setSize(next.width, next.height);
    });
  }

  return (
    <section
      ref={frame}
      className={`assistant-window${open ? "" : " minimized"}`}
      style={open ? { width, height } : undefined}
      data-testid="assistant-window"
    >
      <header>
        <button type="button" className="assistant-title" aria-expanded={open} onClick={() => setOpen(!open)}>
          AI assistant
        </button>
        <button
          type="button"
          className="btn small"
          aria-label={open ? "Minimize AI assistant" : "Open AI assistant"}
          onClick={() => setOpen(!open)}
        >
          {open ? "–" : "▴"}
        </button>
      </header>
      <div className="assistant-body" hidden={!open}>
        <ChatPanel />
      </div>
      {open && <div className="panel-grip assistant-grip" role="separator" aria-label="Resize AI assistant" onPointerDown={startResize} />}
    </section>
  );
}
