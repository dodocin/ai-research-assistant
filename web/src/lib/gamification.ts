// Gamification is OFF by default and a visible toggle. It's a per-device UI
// preference, so it lives in localStorage — the app never assumes you want it.

const KEY = "radar-gamification";

export function readGamification(): boolean {
  try {
    return localStorage.getItem(KEY) === "on";
  } catch {
    return false;
  }
}

export function writeGamification(on: boolean): void {
  try {
    localStorage.setItem(KEY, on ? "on" : "off");
  } catch {
    // ignore — stays off
  }
}
