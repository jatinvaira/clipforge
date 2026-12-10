import type { Metadata } from "next";
import { JetBrains_Mono, Plus_Jakarta_Sans, Space_Grotesk } from "next/font/google";
import "./globals.css";

const display = Space_Grotesk({ subsets: ["latin"], variable: "--font-display", weight: ["500", "600", "700"] });
const sans = Plus_Jakarta_Sans({ subsets: ["latin"], variable: "--font-sans", weight: ["400", "500", "600", "700"] });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono", weight: ["400", "500", "600"] });

export const metadata: Metadata = {
  title: "ClipForge Studio — Multi-Use-Case AI Video & Clipping SaaS",
  description:
    "Turn livestreams, podcasts, lectures, product demos, and creator videos into multi-format clips with smart layouts, word-synced captions, AI thumbnails, team approvals, and scheduled publishing.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${sans.variable} ${mono.variable} dark`}>
      <body className="min-h-screen antialiased selection:bg-[#ff3d7f]/30 selection:text-white">{children}</body>
    </html>
  );
}
