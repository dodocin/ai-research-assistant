// Swappable design directions (M6). Each theme is a palette + type + radius
// applied over the one layout, chosen in Settings and remembered per browser.
// The token values live in globals.css under `[data-theme="<id>"]`; the no-flash
// script in layout.tsx applies the saved one before first paint.

export type ThemeId = "workbench" | "macos" | "obsidian" | "retro" | "pixel";

export type ThemeMeta = { id: ThemeId; label: string; blurb: string };

export const THEMES: ThemeMeta[] = [
  { id: "workbench", label: "Workbench", blurb: "Warm paper, amber accent — the default desk." },
  { id: "macos", label: "macOS Native", blurb: "Bright and familiar, with that first-party blue." },
  { id: "obsidian", label: "Obsidian", blurb: "Dark, dense, violet — a tool for power users." },
  { id: "retro", label: "Retro Print", blurb: "Cream paper, oxblood ink, serif type." },
  { id: "pixel", label: "Pixel Arcade", blurb: "Navy, neon mint, mono, hard edges." },
];

export const DEFAULT_THEME: ThemeId = "workbench";

const KEY = "radar.theme";

function isTheme(v: string | null): v is ThemeId {
  return !!v && THEMES.some((t) => t.id === v);
}

export function readTheme(): ThemeId {
  try {
    const v = localStorage.getItem(KEY);
    if (isTheme(v)) return v;
  } catch {
    // ignore — private mode, blocked storage
  }
  return DEFAULT_THEME;
}

export function applyTheme(id: ThemeId): void {
  if (typeof document !== "undefined") {
    document.documentElement.setAttribute("data-theme", id);
  }
}

export function writeTheme(id: ThemeId): void {
  try {
    localStorage.setItem(KEY, id);
  } catch {
    // ignore — the attribute below still switches the look for this session
  }
  applyTheme(id);
}
