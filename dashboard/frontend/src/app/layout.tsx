import type { Metadata } from "next";
import { Lora, Source_Sans_3 } from "next/font/google";
import type { ReactNode } from "react";
import { AppShell } from "@/components/layout/app-shell";
import { Providers } from "./providers";
import "./globals.css";

const sourceSans = Source_Sans_3({ subsets: ["latin"], variable: "--font-source-sans", display: "swap" });
const lora = Lora({ subsets: ["latin"], weight: ["600", "700"], variable: "--font-lora", display: "swap" });

export const metadata: Metadata = {
  title: "Care Potential Dashboard",
  description:
    "Estimated claims-based utilization of breast cancer care services in the North region of Brazil, from ANS open data. Built by Pathways.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`h-full antialiased ${sourceSans.variable} ${lora.variable}`}>
      <body className="min-h-full bg-slate-50 text-slate-900">
        <Providers>
          <AppShell>{children}</AppShell>
        </Providers>
      </body>
    </html>
  );
}
