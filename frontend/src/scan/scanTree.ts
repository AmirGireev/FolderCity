// Turns a folder tree into the scan format.
import {
  DEFAULT_LIMITS,
  type ScanLimits,
  hasBinaryExtension,
  isBlankText,
  shouldSkipDirectory,
  isEnvTemplate,
  redactEnvTemplate,
  shouldSkipFile,
} from "./rules";
import type { ScanFile, ScanResult } from "../types/scan";

export interface FsFile {
  kind: "file";
  name: string;
  size: number;
  read(): Promise<Uint8Array>;
}

export interface FsDirectory {
  kind: "directory";
  name: string;
  list(): Promise<FsNode[]>;
}

export type FsNode = FsFile | FsDirectory;

// Null for binary
export function decodeText(data: Uint8Array): string | null {
  const head = data.length > 8000 ? data.subarray(0, 8000) : data;
  if (head.includes(0)) return null;
  try {
    return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(data);
  } catch {
    return null;
  }
}

async function buildFile(path: string, file: FsFile, limits: ScanLimits): Promise<ScanFile> {
  const { size } = file;
  if (hasBinaryExtension(file.name)) {
    return { path, size, content: null, omitted: "binary", isEmpty: size === 0 };
  }
  if (size > limits.maxFileBytes) {
    return { path, size, content: null, omitted: "too_large", isEmpty: false };
  }
  const text = decodeText(await file.read());
  if (text === null) {
    return { path, size, content: null, omitted: "binary", isEmpty: size === 0 };
  }
  const content = isEnvTemplate(file.name) ? redactEnvTemplate(text) : text;
  return { path, size, content, omitted: null, isEmpty: isBlankText(content) };
}

function compareText(a: string, b: string): number {
  if (a < b) return -1;
  if (a > b) return 1;
  return 0;
}

function byName(a: FsNode, b: FsNode): number {
  return compareText(a.name, b.name);
}

function byPath(a: ScanFile, b: ScanFile): number {
  return compareText(a.path, b.path);
}

export async function scanTree(
  root: FsDirectory,
  limits: ScanLimits = DEFAULT_LIMITS,
): Promise<ScanResult> {
  const files: ScanFile[] = [];
  const directories: string[] = [];
  const emptyDirectories: string[] = [];
  let truncated = false;
  let stop = false;

  // Returns true if files found
  async function walk(dir: FsDirectory, rel: string, depth: number): Promise<boolean> {
    let hasFile = false;
    let entries: FsNode[];
    try {
      entries = [...(await dir.list())].sort(byName);
    } catch {
      return false;
    }
    for (const entry of entries) {
      if (stop) break;
      const childRel = rel ? `${rel}/${entry.name}` : entry.name;
      if (entry.kind === "directory") {
        if (shouldSkipDirectory(entry.name)) continue;
        if (depth + 1 > limits.maxDepth) {
          truncated = true;
          hasFile = true;
          continue;
        }
        directories.push(childRel);
        if (await walk(entry, childRel, depth + 1)) hasFile = true;
        else emptyDirectories.push(childRel);
      } else {
        if (shouldSkipFile(entry.name)) continue;
        hasFile = true;
        if (files.length >= limits.maxFiles) {
          truncated = true;
          stop = true;
          break;
        }
        try {
          files.push(await buildFile(childRel, entry, limits));
        } catch {
          continue;
        }
      }
    }
    return hasFile;
  }

  await walk(root, "", 0);

  return {
    schemaVersion: "1.0",
    rootName: root.name,
    directories: directories.sort(),
    emptyDirectories: emptyDirectories.sort(),
    files: files.sort(byPath),
    truncated,
  };
}
