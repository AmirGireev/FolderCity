// A small bar over the 3D view with a fullscreen button and a switch for showing the code when double-clicking a file.
"use client";

import { useEffect } from "react";
import { useCityStore } from "../../src/city/store";

export function FullscreenBar() {
  const fullscreen = useCityStore((state) => state.fullscreen);
  const showCode = useCityStore((state) => state.showCodeOnClick);
  const setFullscreen = useCityStore((state) => state.setFullscreen);
  const setShowCode = useCityStore((state) => state.setShowCodeOnClick);

  useEffect(() => {
    const onChange = () => setFullscreen(document.fullscreenElement !== null);
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && document.fullscreenElement === null) setFullscreen(false);
    };
    document.addEventListener("fullscreenchange", onChange);
    window.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("fullscreenchange", onChange);
      window.removeEventListener("keydown", onKey);
      setFullscreen(false);
    };
  }, [setFullscreen]);

  async function toggle() {
    if (fullscreen) {
      if (document.fullscreenElement) await document.exitFullscreen().catch(() => undefined);
      setFullscreen(false);
      return;
    }
    setFullscreen(true);
    try {
      await document.documentElement.requestFullscreen();
    } catch {
      setFullscreen(true);
    }
  }

  return (
    <div className="fullscreen-bar" data-testid="fullscreen-bar">
      <button type="button" className="btn small" onClick={() => void toggle()}>
        {fullscreen ? "Exit fullscreen" : "Fullscreen"}
      </button>
      <label>
        <input type="checkbox" checked={showCode} onChange={(event) => setShowCode(event.target.checked)} />
        Show code on double-click
      </label>
    </div>
  );
}
