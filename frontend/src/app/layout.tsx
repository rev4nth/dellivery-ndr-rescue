import type { Metadata, Viewport } from "next";
import {
  IBM_Plex_Mono,
  IBM_Plex_Sans,
  IBM_Plex_Sans_Devanagari,
  Noto_Sans_Tamil,
} from "next/font/google";

import "./globals.css";

const plex = IBM_Plex_Sans({
  variable: "--font-plex",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
});
const mono = IBM_Plex_Mono({
  variable: "--font-plex-mono",
  subsets: ["latin"],
  weight: ["400"],
  preload: false,
});
// Loaded only when a page shows Hindi or Tamil.
const devanagari = IBM_Plex_Sans_Devanagari({
  variable: "--font-plex-devanagari",
  subsets: ["devanagari"],
  weight: ["400", "500"],
  preload: false,
});
const tamil = Noto_Sans_Tamil({
  variable: "--font-tamil",
  subsets: ["tamil"],
  weight: ["400", "500"],
  preload: false,
});

export const metadata: Metadata = {
  title: { default: "NDR Rescue", template: "%s | NDR Rescue" },
  description: "Dellivery operations console for failed deliveries",
};
export const viewport: Viewport = { themeColor: "#0b5e63" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${plex.variable} ${mono.variable} ${devanagari.variable} ${tamil.variable} h-full antialiased`}
    >
      <body className="min-h-full">{children}</body>
    </html>
  );
}
