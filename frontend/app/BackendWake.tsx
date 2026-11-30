// Wakes the sleeping backend on page load and shows a short note while it is still starting.
"use client";

import { useEffect, useState } from "react";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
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
      try {
        const response = await fetch(`${API_URL}/health`, { cache: "no-store" });
        if (response.ok) {
          stopped = true;
          clearTimeout(note);
          setWaking(false);
          return;
        }
      } catch {
        // the server is still starting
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

  if (!waking) return null;
  return (
    <p className="waking" role="status">
      <span className="spinner" aria-hidden="true" /> Waking the server… this can take up to a minute after a quiet period.
    </p>
  );
}
