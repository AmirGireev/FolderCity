// The right sidebar: details, layer switches and folder tree, each foldable; it can be hidden or resized and also works in fullscreen.
"use client";

import type { PointerEvent as ReactPointerEvent } from "react";
import { trackDrag } from "../../src/city/drag";
import { useLayoutStore } from "../../src/city/layoutStore";
import { clampSidebarWidth } from "../../src/city/paneLayout";
import { useCityStore } from "../../src/city/store";
import { Collapsible } from "./Collapsible";
import { FolderTree } from "./FolderTree";
import { Inspector } from "./Inspector";
import { LayerPanel } from "./LayerPanel";

export function Sidebar() {
  const hidden = useLayoutStore((state) => state.sidebarHidden);
  const width = useLayoutStore((state) => state.sidebarWidth);
  const setHidden = useLayoutStore((state) => state.setSidebarHidden);
  const setWidth = useLayoutStore((state) => state.setSidebarWidth);
  const extended = useCityStore((state) => state.extendedDetails);
  const setExtended = useCityStore((state) => state.setExtendedDetails);

  function startResize(event: ReactPointerEvent<HTMLDivElement>) {
    const startWidth = width;
    trackDrag(event, (dx) => setWidth(clampSidebarWidth(startWidth - dx, window.innerWidth)));
  }

  if (hidden) {
    return (
      <aside className="sidebar hidden" data-testid="sidebar">
        <button type="button" className="sidebar-toggle" aria-label="Show sidebar" onClick={() => setHidden(false)}>
          «
        </button>
      </aside>
    );
  }

  return (
    <aside className="sidebar" style={{ width }} data-testid="sidebar">
      <div className="panel-grip sidebar-grip" role="separator" aria-label="Resize sidebar" onPointerDown={startResize} />
      <div className="sidebar-scroll">
        <button type="button" className="sidebar-toggle" aria-label="Hide sidebar" onClick={() => setHidden(true)}>
          »
        </button>
        <Collapsible
          title="Details"
          headerExtra={
            <label className="ext-toggle">
              <input type="checkbox" checked={extended} onChange={(event) => setExtended(event.target.checked)} />
              Extended details
            </label>
          }
        >
          <Inspector />
        </Collapsible>
        <Collapsible title="Layers">
          <LayerPanel />
        </Collapsible>
        <Collapsible title="Folders" grow>
          <FolderTree />
        </Collapsible>
      </div>
    </aside>
  );
}
