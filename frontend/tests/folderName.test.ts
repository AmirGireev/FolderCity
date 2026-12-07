// Tests the folder name on a platform: own name only, size by width, shortening and the spot at the front edge.
import { describe, expect, it } from "vitest";
import { fitName, folderNameLayout, NAME_MAX_FONT_SIZE, NAME_STRIP_DEPTH } from "../src/city/folderName";
import type { CityNode } from "../src/types/cityModel";

function folder(name: string, width: number, depth = 20): CityNode {
  return { id: `src/${name}`, name, dimensions: { position: { x: 1, y: 2, z: 3 }, width, depth, height: 1 } } as unknown as CityNode;
}

describe("folder name on the platform", () => {
  it("writes only the folder's own name at the front edge, just above the platform", () => {
    const layout = folderNameLayout(folder("components", 40))!;
    expect(layout.text).toBe("components");
    expect(layout.y).toBe(3);
    expect(layout.z).toBe(3 + 20 - NAME_STRIP_DEPTH / 2);
  });

  it("uses big letters on wide platforms and smaller ones on narrow platforms", () => {
    expect(folderNameLayout(folder("src", 80))!.fontSize).toBe(NAME_MAX_FONT_SIZE);
    expect(folderNameLayout(folder("components", 8))!.fontSize).toBeLessThan(NAME_MAX_FONT_SIZE);
  });

  it("shortens a name that does not fit and skips platforms that are too small", () => {
    expect(fitName("very-long-folder-name", 6, 1)).toBe("very-long…");
    expect(fitName("abc", 1, 1)).toBeNull();
    expect(folderNameLayout(folder("src", 2))).toBeNull();
    expect(folderNameLayout(folder("src", 40, 1))).toBeNull();
  });
});
