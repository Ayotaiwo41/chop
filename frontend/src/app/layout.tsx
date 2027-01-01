import type { Metadata } from "next";
import { Libre_Franklin, Reenie_Beanie, Young_Serif } from "next/font/google";
import Link from "next/link";

import { PrintFilter } from "@/components/art/food-art";
import { cn } from "@/lib/utils";

import "./globals.css";

const body = Libre_Franklin({ subsets: ["latin"], variable: "--font-franklin" });
const heading = Young_Serif({ subsets: ["latin"], weight: "400", variable: "--font-young" });
const note = Reenie_Beanie({ subsets: ["latin"], weight: "400", variable: "--font-reenie" });

export const metadata: Metadata = {
  title: { default: "Chop", template: "%s | Chop" },
  description: "Turn a grocery budget into meals.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={cn(body.variable, heading.variable, note.variable)}>
      <body className="flex min-h-dvh flex-col md:bg-card">
        <PrintFilter />
        <header className="mx-auto w-full max-w-5xl px-5 py-3">
          <Link href="/" className="inline-flex min-h-11 items-center font-heading text-2xl text-print">
            Chop
          </Link>
        </header>
        {children}
        <footer className="mx-auto mt-auto w-full max-w-5xl px-5 py-6 text-sm text-muted-foreground">
          Name inspired by “Fall” by Davido.
        </footer>
      </body>
    </html>
  );
}
