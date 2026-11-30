// The demo cards on the start page: one click opens a prepared city without scanning anything.
"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { fetchDemoIndex, loadDemo, type DemoEntry } from "../src/demos/demos";
import { useCityStore } from "../src/city/store";

export function DemoPanel() {
  const router = useRouter();
  const [demos, setDemos] = useState<DemoEntry[]>([]);
  const [loading, setLoading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchDemoIndex()
      .then(setDemos)
      .catch(() => setDemos([]));
  }, []);

  async function open(entry: DemoEntry) {
    setLoading(entry.id);
    setError(null);
    try {
      const { city, scan, contents } = await loadDemo(entry);
      useCityStore.getState().setCity(city, contents, scan);
      router.push("/city");
    } catch (err) {
      setError(err instanceof Error ? err.message : "The demo could not be loaded.");
      setLoading(null);
    }
  }

  if (demos.length === 0) return null;

  return (
    <section className="demos" aria-label="Demos">
      <h2>Try a demo</h2>
      <p className="hint">No upload needed. Pick a project and look around.</p>
      <div className="demo-cards">
        {demos.map((demo) => (
          <button key={demo.id} type="button" className="demo-card" disabled={loading !== null} onClick={() => void open(demo)}>
            <strong>{demo.title}</strong>
            <span>{demo.description}</span>
            <small>
              {demo.languages} · {demo.license} license
            </small>
            {loading === demo.id && <em>Opening…</em>}
          </button>
        ))}
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
