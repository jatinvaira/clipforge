import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "ClipForge Studio — Multi-Use-Case AI Video & Clipping SaaS",
  description:
    "Turn livestreams, podcasts, lectures, product demos, and creator videos into multi-format clips with smart layouts, word-synced captions, AI thumbnails, team approvals, and scheduled publishing.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap"
        />
      </head>
      <body className="min-h-screen antialiased selection:bg-[#ff3d7f]/30 selection:text-white">{children}</body>
    </html>
  );
}
