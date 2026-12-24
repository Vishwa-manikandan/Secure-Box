import type { Metadata } from 'next';
import './globals.css';
import { Sidebar } from '@/components/Sidebar';

export const metadata: Metadata = {
  title: 'Securebox',
  description: 'Find exposed secrets and insecure code in your repositories.',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Sidebar />
        <main className="lg:ml-60 px-4 py-6 sm:px-8 lg:py-10 max-w-[1240px]">{children}</main>
      </body>
    </html>
  );
}
