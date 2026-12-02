// The layer switches in two groups: display options, and analysis layers that stay off until the user turns them on.
"use client";

import { LAYER_DEFINITIONS, LAYER_GROUP_TITLES, type LayerGroup } from "../../src/city/layers";
import { useCityStore } from "../../src/city/store";

const GROUPS: LayerGroup[] = ["display", "analysis"];

export function LayerPanel() {
  const city = useCityStore((state) => state.city);
  const layers = useCityStore((state) => state.layers);
  const setLayer = useCityStore((state) => state.setLayer);

  return (
    <div className="layer-groups" aria-label="Layers" role="group">
      {GROUPS.map((group) => (
        <section key={group}>
          <h4 className="layer-group-title">{LAYER_GROUP_TITLES[group]}</h4>
          <ul className="layer-list">
            {LAYER_DEFINITIONS.filter((layer) => layer.group === group).map((layer) => {
              const available = layer.isAvailable(city);
              const empty = available && layer.hasData !== undefined && !layer.hasData(city);
              return (
                <li key={layer.key}>
                  <label className={available ? undefined : "disabled"}>
                    <input
                      type="checkbox"
                      checked={available && layers[layer.key]}
                      disabled={!available}
                      onChange={(event) => setLayer(layer.key, event.target.checked)}
                    />
                    {layer.label}
                    {!available && <small> (coming soon)</small>}
                    {empty && <small> (none found)</small>}
                  </label>
                </li>
              );
            })}
          </ul>
        </section>
      ))}
    </div>
  );
}
