import type { Metadata, Viewport } from "next";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Securebox", template: "%s · Securebox" },
  description: "Find leaked secrets and risky code in your projects, and fix them safely.",
  robots: { index: false, follow: false },
};

export const viewport: Viewport = { themeColor: "#dcdcde", viewportFit: "cover" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${GeistSans.variable} ${GeistMono.variable}`}>
      <body>{children}</body>
    </html>
  );
}
