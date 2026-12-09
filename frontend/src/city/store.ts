// The state store: city, selection, hover, fullscreen and code toggle, tree expansion, collapsed folders, layer switches, file contents, highlighted lines and camera requests.
import { create } from "zustand";
import type { ArchitectureNode, CityModel, CityNode } from "../types/cityModel";
import type { ScanResult } from "../types/scan";
import { buildCollapseIndex, type CollapseIndex } from "./collapse";
import { defaultLayers, type LayerKey, type Layers } from "./layers";
import { buildRelations, EMPTY_RELATIONS, type Relations } from "./relations";
import { ancestorIds, isFileNode } from "./tree";

export type { Layers } from "./layers";

export interface CameraRequest {
  nodeId: string;
  instant: boolean;
  seq: number;
}

export interface HighlightRange {
  fileId: string;
  startLine: number;
  endLine: number;
  seq: number;
}

interface CityState {
  city: CityModel | null;
  nodesById: Map<string, CityNode>;
  selectedId: string | null;
  selectedArchId: string | null;
  codeOpened: boolean;
  codeShown: boolean;
  fullscreen: boolean;
  showCodeOnClick: boolean;
  extendedDetails: boolean;
  archById: ReadonlyMap<string, ArchitectureNode>;
  hoverId: string | null;
  expandedIds: ReadonlySet<string>;
  autoExpandedIds: ReadonlySet<string>;
  collapseIndex: CollapseIndex | null;
  collapsedIds: ReadonlySet<string>;
  contents: ReadonlyMap<string, string | null>;
  scan: ScanResult | null;
  relations: Relations;
  highlight: HighlightRange | null;
  layers: Layers;
  cameraRequest: CameraRequest | null;
  setCity: (city: CityModel | null, contents?: ReadonlyMap<string, string | null>, scan?: ScanResult) => void;
  select: (id: string | null) => void;
  openCode: (id: string) => void;
  closeCode: () => void;
  selectArch: (id: string | null) => void;
  selectAndFly: (id: string) => void;
  hover: (id: string | null) => void;
  toggleExpanded: (id: string) => void;
  highlightLines: (fileId: string, startLine: number, endLine: number) => void;
  setExtendedDetails: (on: boolean) => void;
  setFullscreen: (on: boolean) => void;
  setShowCodeOnClick: (on: boolean) => void;
  setCollapsed: (ids: ReadonlySet<string>) => void;
  setLayer: (layer: LayerKey, on: boolean) => void;
  flyTo: (nodeId: string) => void;
}

export const useCityStore = create<CityState>((set, get) => ({
  city: null,
  nodesById: new Map(),
  selectedId: null,
  selectedArchId: null,
  codeOpened: false,
  codeShown: false,
  fullscreen: false,
  showCodeOnClick: true,
  extendedDetails: false,
  archById: new Map(),
  hoverId: null,
  expandedIds: new Set(),
  autoExpandedIds: new Set(),
  collapseIndex: null,
  collapsedIds: new Set(),
  contents: new Map(),
  scan: null,
  relations: EMPTY_RELATIONS,
  highlight: null,
  layers: defaultLayers(),
  cameraRequest: null,

  // Reset all state
  setCity: (city, contents, scan) =>
    set((state) => ({
      city,
      nodesById: new Map((city?.nodes ?? []).map((node) => [node.id, node])),
      selectedId: null,
      selectedArchId: null,
      codeOpened: false,
      codeShown: false,
      archById: new Map((city?.architecture ?? []).map((item) => [item.id, item])),
      hoverId: null,
      expandedIds: new Set(city ? [city.rootId] : []),
      autoExpandedIds: new Set(),
      collapseIndex: city ? buildCollapseIndex(city) : null,
      collapsedIds: new Set(),
      contents: contents ?? new Map(),
      scan: scan ?? null,
      relations: city ? buildRelations(city.edges) : EMPTY_RELATIONS,
      highlight: null,
      cameraRequest: city
        ? { nodeId: city.rootId, instant: true, seq: (state.cameraRequest?.seq ?? 0) + 1 }
        : null,
    })),

  select: (id) =>
    set((state) => {
      const node = id === null ? undefined : state.nodesById.get(id);
      if (id === null || !node) return { selectedId: null, selectedArchId: null, highlight: null, codeShown: false };
      // Auto-expand parents
      const ancestors = ancestorIds(id, state.nodesById);
      const keep = new Set([id, ...ancestors]);
      const expanded = new Set(state.expandedIds);
      const auto = new Set<string>();
      for (const opened of state.autoExpandedIds) {
        if (keep.has(opened)) auto.add(opened);
        else expanded.delete(opened);
      }
      for (const ancestor of ancestors) {
        if (!expanded.has(ancestor)) {
          expanded.add(ancestor);
          auto.add(ancestor);
        }
      }
      return {
        selectedId: id,
        codeShown: state.codeShown && isFileNode(node),
        selectedArchId: id === state.selectedId ? state.selectedArchId : null,
        highlight: state.highlight?.fileId === id ? state.highlight : null,
        expandedIds: expanded,
        autoExpandedIds: auto,
      };
    }),

  // Jump to code
  selectArch: (id) => {
    const item = id === null ? undefined : get().archById.get(id);
    if (!item) {
      set({ selectedArchId: null });
      return;
    }
    get().highlightLines(item.fileId, item.line, item.line);
    get().select(item.fileId);
    set({ selectedArchId: item.id });
  },

  openCode: (id) => {
    get().select(id);
    const node = get().nodesById.get(id);
    if (!node || !isFileNode(node) || !get().showCodeOnClick) return;
    set({ codeShown: true, codeOpened: true });
  },

  closeCode: () => {
    get().select(null);
    if (!get().fullscreen) set({ codeOpened: false });
  },

  selectAndFly: (id) => {
    get().select(id);
    get().flyTo(id);
  },

  hover: (id) => set({ hoverId: id }),

  toggleExpanded: (id) =>
    set((state) => {
      const next = new Set(state.expandedIds);
      if (!next.delete(id)) next.add(id);
      const auto = new Set(state.autoExpandedIds);
      auto.delete(id);
      return { expandedIds: next, autoExpandedIds: auto };
    }),

  // Normalize line range
  highlightLines: (fileId, startLine, endLine) => {
    const node = get().nodesById.get(fileId);
    if (!node || !isFileNode(node)) return;
    get().openCode(fileId);
    const low = Math.max(1, Math.min(startLine, endLine));
    const high = Math.max(low, startLine, endLine);
    set((state) => ({ highlight: { fileId, startLine: low, endLine: high, seq: (state.highlight?.seq ?? 0) + 1 } }));
  },

  setExtendedDetails: (on) => set({ extendedDetails: on }),

  setFullscreen: (on) => set({ fullscreen: on }),

  setShowCodeOnClick: (on) => set({ showCodeOnClick: on }),

  setCollapsed: (ids) => set({ collapsedIds: ids }),

  setLayer: (layer, on) => set((state) => ({ layers: { ...state.layers, [layer]: on } })),

  flyTo: (nodeId) => {
    if (!get().nodesById.has(nodeId)) return;
    set((state) => ({ cameraRequest: { nodeId, instant: false, seq: (state.cameraRequest?.seq ?? 0) + 1 } }));
  },
}));
