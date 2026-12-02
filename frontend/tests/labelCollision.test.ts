// Tests that overlapping labels are dropped and earlier labels win.
import { describe, expect, it } from "vitest";
import { pickVisibleLabels } from "../src/city/labelCollision";

const box = (x: number, y: number) => ({ x, y, width: 60, height: 20 });

describe("pickVisibleLabels", () => {
  it("keeps labels that are far apart", () => {
    expect(pickVisibleLabels([box(0, 0), box(100, 0), box(0, 40)])).toEqual([true, true, true]);
  });

  it("drops a label that overlaps an earlier one", () => {
    expect(pickVisibleLabels([box(0, 0), box(30, 5), box(200, 0)])).toEqual([true, false, true]);
  });

  it("does not let a dropped label block others", () => {
    expect(pickVisibleLabels([box(0, 0), box(30, 0), box(70, 0)])).toEqual([true, false, true]);
  });

  it("hides labels without a screen position", () => {
    expect(pickVisibleLabels([null, box(0, 0)])).toEqual([false, true]);
  });

  it("treats labels that only touch as not overlapping", () => {
    expect(pickVisibleLabels([box(0, 0), box(60, 0)])).toEqual([true, true]);
  });
});
