import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { Suspense } from "react";
import { AuthGate } from "@/components/auth-gate";
import { Sidebar } from "@/components/sidebar";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Software Factory",
  description: "Turn requests into reviewed-ready pull requests, automatically.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}>
      <body className="flex h-full font-sans text-sm">
        <AuthGate>
          <Suspense>
            <Sidebar />
          </Suspense>
          <main className="flex-1 overflow-auto p-6">{children}</main>
        </AuthGate>
      </body>
    </html>
  );
}
