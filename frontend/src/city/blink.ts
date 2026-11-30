// Numbers and helpers for the fast white blink of the selected item and the light hover tint.
export const BLINK_SPEED = 4.5;
export const HOVER_LIGHTEN = 0.35;

export function blinkAmount(phase: number): number {
  return 0.5 + 0.5 * Math.sin(phase);
}
