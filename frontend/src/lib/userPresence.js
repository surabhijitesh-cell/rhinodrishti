// Real use: was the mouse, touch screen or keyboard used in the last few minutes?
// Sent with every request so an open but unattended tab is not counted as active.
export const IN_USE_MS = 5 * 60 * 1000;
const EVENTS = ["pointerdown", "pointermove", "keydown", "wheel", "touchstart"];

let lastInput = 0;

export function isInUse(now = Date.now()) {
  return lastInput > 0 && now - lastInput <= IN_USE_MS;
}

/** Start listening; returns the clean-up function. */
export function watchPresence() {
  const mark = () => { lastInput = Date.now(); };
  EVENTS.forEach((e) => window.addEventListener(e, mark, { passive: true, capture: true }));
  return () => EVENTS.forEach((e) => window.removeEventListener(e, mark, { capture: true }));
}
