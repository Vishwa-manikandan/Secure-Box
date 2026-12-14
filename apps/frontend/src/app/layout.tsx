import type { Metadata, Viewport } from "next";
import { GeistSans } from "geist/font/sans";
import { GeistMono } from "geist/font/mono";

import { AppShell } from "@/components/shell/app-shell";
import { WorkspaceProvider } from "@/providers/workspace-provider";

import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "Securebox — repository security workspace",
    template: "%s · Securebox",
  },
  description:
    "A dark-first security workspace for repository scanning, findings review and coverage reporting.",
  robots: { index: false, follow: false },
};

export const viewport: Viewport = {
  themeColor: "#0a0b0e",
  colorScheme: "dark",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`dark ${GeistSans.variable} ${GeistMono.variable}`}>
      <body>
        <WorkspaceProvider>
          <AppShell>{children}</AppShell>
        </WorkspaceProvider>
      </body>
    </html>
  );
}
