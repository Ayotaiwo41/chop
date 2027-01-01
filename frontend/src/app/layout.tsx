import type { Metadata } from "next";
import { Libre_Franklin, Reenie_Beanie, Young_Serif } from "next/font/google";
import Link from "next/link";

import { AccountProvider } from "@/components/account/account";
import { PrintFilter } from "@/components/art/food-art";
import { ThemeSwitch } from "@/components/site/theme-switch";
import { HAS_ACCOUNTS } from "@/lib/auth";
import { THEME_SCRIPT } from "@/lib/theme-script";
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
    <html lang="en" suppressHydrationWarning className={cn(body.variable, heading.variable, note.variable)}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="flex min-h-dvh flex-col md:bg-card">
        <PrintFilter />
        <header className="mx-auto flex w-full max-w-5xl items-center gap-2 px-5 py-3">
          <Link href="/" className="inline-flex min-h-11 items-center font-heading text-2xl text-print">
            Chop
          </Link>
          {HAS_ACCOUNTS && (
            <Link href="/saved" className="ml-auto inline-flex min-h-11 items-center px-2 font-medium underline-offset-4 hover:underline">
              Saved
            </Link>
          )}
          <Link href="/about" className={cn(!HAS_ACCOUNTS && "ml-auto", "inline-flex min-h-11 items-center px-2 font-medium underline-offset-4 hover:underline")}>
            About
          </Link>
          <ThemeSwitch />
        </header>
        <AccountProvider>{children}</AccountProvider>
        <footer className="mx-auto mt-auto w-full max-w-5xl px-5 py-6 text-sm text-muted-foreground">
          Name inspired by “Fall” by Davido.
        </footer>
      </body>
    </html>
  );
}
