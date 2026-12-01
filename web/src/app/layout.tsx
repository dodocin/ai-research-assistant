import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

import { PasscodeGate } from "@/components/passcode-gate";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "AI Research Radar",
  description:
    "A personal reading desk for AI news and research — read each paper with a chat beside it that cites the page.",
};

// Apply the saved design direction before first paint, so there's no flash of
// the default theme. Mirrors src/lib/theme.ts (keep the key + default in sync).
const THEME_SCRIPT = `try{var t=localStorage.getItem('radar.theme');document.documentElement.setAttribute('data-theme',['workbench','macos','obsidian','retro','pixel'].indexOf(t)>-1?t:'workbench');}catch(e){document.documentElement.setAttribute('data-theme','workbench');}`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      data-theme="workbench"
      // The no-flash script below sets data-theme from localStorage before React
      // hydrates, so the html attributes intentionally differ from SSR. This
      // suppresses the (expected) hydration warning for this element only.
      suppressHydrationWarning
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="min-h-full flex flex-col">
        <PasscodeGate>{children}</PasscodeGate>
      </body>
    </html>
  );
}
