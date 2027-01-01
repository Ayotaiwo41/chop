"use client";

import { Moon, Sun } from "lucide-react";

function switchTheme() {
  const isDark = document.documentElement.classList.toggle("dark");
  try {
    localStorage.setItem("theme", isDark ? "dark" : "light");
  } catch {}
}

export function ThemeSwitch() {
  return (
    <button type="button" onClick={switchTheme} className="inline-flex size-11 cursor-pointer items-center justify-center rounded-md hover:bg-card">
      <Moon aria-hidden="true" className="size-5 dark:hidden" />
      <Sun aria-hidden="true" className="hidden size-5 dark:block" />
      <span className="sr-only dark:hidden">Switch to dark mode</span>
      <span className="sr-only hidden dark:inline">Switch to light mode</span>
    </button>
  );
}
