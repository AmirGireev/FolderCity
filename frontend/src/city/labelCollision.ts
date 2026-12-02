// Keeps only the labels that do not overlap on screen, giving earlier labels priority.
export interface LabelBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

const overlaps = (a: LabelBox, b: LabelBox) =>
  Math.abs(a.x - b.x) * 2 < a.width + b.width && Math.abs(a.y - b.y) * 2 < a.height + b.height;

export function pickVisibleLabels(boxes: (LabelBox | null)[]): boolean[] {
  const placed: LabelBox[] = [];
  return boxes.map((box) => {
    if (box === null || placed.some((other) => overlaps(box, other))) return false;
    placed.push(box);
    return true;
  });
}
