import { GoTrueClient } from "@supabase/auth-js";

const PROJECT_URL = process.env.NEXT_PUBLIC_SUPABASE_URL;
const PUBLISHABLE_KEY = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;

/** Sign-in stays hidden until both values are set. */
export const HAS_ACCOUNTS = !!PROJECT_URL && !!PUBLISHABLE_KEY;

let client: GoTrueClient | null = null;

/** Used for signing in only. Everything saved goes through Chop's own API. */
export function auth(): GoTrueClient {
  client ??= new GoTrueClient({
    url: `${PROJECT_URL}/auth/v1`,
    headers: { apikey: PUBLISHABLE_KEY ?? "" },
    storageKey: "chop-sign-in",
    flowType: "pkce",
  });
  return client;
}

export async function accessToken(): Promise<string> {
  const { data } = await auth().getSession();
  return data.session?.access_token ?? "";
}
