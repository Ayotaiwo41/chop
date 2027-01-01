"use client";

import { createContext, type ReactNode, useContext, useEffect, useState } from "react";

import { changeSaved, deleteAccount, errorText, getSaved } from "@/lib/api";
import { accessToken, auth, HAS_ACCOUNTS } from "@/lib/auth";
import type { SavedThings } from "@/lib/types";

type Account = {
  status: "off" | "checking" | "out" | "in";
  saved: SavedThings | null;
  error: string | null;
  isBusy: boolean;
  signIn: () => void;
  signOut: () => void;
  reload: () => void;
  change: (kind: "plans" | "recipes", id: string, keep: boolean) => Promise<void>;
  remove: () => Promise<void>;
};

const AccountContext = createContext<Account | null>(null);

export function useAccount(): Account {
  const account = useContext(AccountContext);
  if (!account) throw new Error("useAccount needs an AccountProvider above it.");
  return account;
}

export function AccountProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<string | null | undefined>(HAS_ACCOUNTS ? undefined : null);
  const [saved, setSaved] = useState<SavedThings | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [tries, setTries] = useState(0);

  useEffect(() => {
    if (!HAS_ACCOUNTS) return;
    const { data } = auth().onAuthStateChange((_event, session) => {
      setUser(session?.user.id ?? null);
      if (!session) setSaved(null);
    });
    void auth().initialize().then(({ error: failed }) => {
      if (failed) setError("Google sign-in didn’t finish. Try again.");
    });
    return () => data.subscription.unsubscribe();
  }, []);

  useEffect(() => {
    if (!user) return;
    let isCurrent = true;
    void accessToken().then(getSaved).then(
      (found) => {
        if (!isCurrent) return;
        setSaved(found);
        setError(null);
      },
      (problem) => {
        if (isCurrent) setError(errorText(problem));
      },
    );
    return () => {
      isCurrent = false;
    };
  }, [user, tries]);

  async function attempt(action: () => Promise<void>) {
    setIsBusy(true);
    setError(null);
    try {
      await action();
    } catch (problem) {
      setError(errorText(problem));
    } finally {
      setIsBusy(false);
    }
  }

  const account: Account = {
    status: !HAS_ACCOUNTS ? "off" : user === undefined ? "checking" : user ? "in" : "out",
    saved,
    error,
    isBusy,
    signIn: () =>
      void auth().signInWithOAuth({
        provider: "google",
        options: { redirectTo: `${location.origin}${location.pathname}` },
      }),
    signOut: () => void auth().signOut({ scope: "local" }),
    reload: () => {
      setError(null);
      setTries((count) => count + 1);
    },
    change: (kind, id, keep) =>
      attempt(async () => {
        const token = await accessToken();
        await changeSaved(token, kind, id, keep);
        setSaved(await getSaved(token));
      }),
    remove: () =>
      attempt(async () => {
        await deleteAccount(await accessToken());
        await auth().signOut({ scope: "local" });
      }),
  };
  return <AccountContext value={account}>{children}</AccountContext>;
}
