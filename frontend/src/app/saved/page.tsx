import type { Metadata } from "next";

import { SavedView } from "@/components/account/saved-view";

export const metadata: Metadata = { title: "Saved", robots: { index: false } };

export default function SavedPage() {
  return (
    <main className="bound-page">
      <h1 className="mb-6 text-4xl md:text-5xl">Saved</h1>
      <SavedView />
    </main>
  );
}
