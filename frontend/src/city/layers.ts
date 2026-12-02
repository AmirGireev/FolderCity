// Defines the layer switches and tells which ones can be used and which ones found something.
import type { ArchitectureKind, CityModel } from "../types/cityModel";

export const LAYER_KEYS = [
  "emptyFiles",
  "emptyFolders",
  "mergeFolders",
  "apiGates",
  "databases",
  "externalServices",
  "servers",
  "dataPaths",
  "errors",
] as const;
export type LayerKey = (typeof LAYER_KEYS)[number];
export type Layers = Record<LayerKey, boolean>;
export type LayerGroup = "display" | "analysis";

export interface LayerDefinition {
  key: LayerKey;
  label: string;
  group: LayerGroup;
  defaultOn: boolean;
  isAvailable: (city: CityModel | null) => boolean;
  hasData?: (city: CityModel | null) => boolean;
}

const hasArchitecture = (kind: ArchitectureKind) => (city: CityModel | null) =>
  city?.architecture.some((item) => item.kind === kind) ?? false;

const always = () => true;

export const LAYER_GROUP_TITLES: Record<LayerGroup, string> = {
  display: "Display",
  analysis: "Analysis (off by default)",
};

export const LAYER_DEFINITIONS: readonly LayerDefinition[] = [
  { key: "emptyFiles", label: "Empty files", group: "display", defaultOn: true, isAvailable: always },
  { key: "emptyFolders", label: "Empty folders", group: "display", defaultOn: true, isAvailable: always },
  { key: "mergeFolders", label: "Merge far folders into blocks", group: "display", defaultOn: true, isAvailable: always },
  { key: "apiGates", label: "API gates", group: "analysis", defaultOn: false, isAvailable: always, hasData: hasArchitecture("api") },
  { key: "databases", label: "Databases", group: "analysis", defaultOn: false, isAvailable: always, hasData: hasArchitecture("database") },
  { key: "externalServices", label: "External services", group: "analysis", defaultOn: false, isAvailable: always, hasData: hasArchitecture("external") },
  { key: "servers", label: "Servers and containers", group: "analysis", defaultOn: false, isAvailable: always, hasData: hasArchitecture("server") },
  {
    key: "dataPaths",
    label: "Data paths (presumed)",
    group: "analysis",
    defaultOn: false,
    isAvailable: always,
    hasData: (city) => hasArchitecture("api")(city) && hasArchitecture("database")(city),
  },
  {
    key: "errors",
    label: "Findings (lint and rules)",
    group: "analysis",
    defaultOn: false,
    isAvailable: always,
    hasData: (city) => (city?.findings.length ?? 0) > 0,
  },
];

export function defaultLayers(): Layers {
  return Object.fromEntries(LAYER_DEFINITIONS.map((layer) => [layer.key, layer.defaultOn])) as Layers;
}
