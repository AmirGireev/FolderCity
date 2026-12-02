// Wakes the sleeping backend on page load and shows a short note while it is still starting.
"use client";

import { useEffect, useState } from "react";
import { API_URL } from "../src/backend";

const SHOW_AFTER_MS = 1500;
const RETRY_MS = 4000;
const MAX_TRIES = 30;

export function BackendWake() {
  const [waking, setWaking] = useState(false);

  useEffect(() => {
    let stopped = false;
    let tries = 0;
    const note = setTimeout(() => {
      if (!stopped) setWaking(true);
    }, SHOW_AFTER_MS);

    async function ping() {
      tries += 1;
      const ready = await fetch(`${API_URL}/health`, { cache: "no-store" }).then(
        (response) => response.ok,
        () => false,
      );
      if (ready) {
        stopped = true;
        clearTimeout(note);
        setWaking(false);
        return;
      }
      if (!stopped && tries < MAX_TRIES) setTimeout(() => void ping(), RETRY_MS);
      else {
        stopped = true;
        setWaking(false);
      }
    }

    void ping();
    return () => {
      stopped = true;
      clearTimeout(note);
    };
  }, []);

  return (
    <div className="waking-slot" role="status">
      {waking && (
        <p className="waking">
          <span className="spinner" aria-hidden="true" /> Waking the server… this can take up to a minute after a quiet period.
        </p>
      )}
    </div>
  );
}
