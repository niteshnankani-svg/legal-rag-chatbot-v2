"use client";

// Google sign-in through Supabase (D52). The website gets a wristband (access token)
// and sends it with every question; the API checks it (api/auth.py).
import { createClient, type Session, type SupabaseClient } from "@supabase/supabase-js";
import { useEffect, useState } from "react";

const URL = process.env.NEXT_PUBLIC_SUPABASE_URL;
const KEY = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY; // public by design, not a secret

// Without these two settings (e.g. on the Mac) the site runs without sign-in.
export const LOGIN_ON = Boolean(URL && KEY);

let client: SupabaseClient | null = null;

function supabase(): SupabaseClient | null {
  if (!LOGIN_ON || typeof window === "undefined") return null;
  client ??= createClient(URL!, KEY!);
  return client;
}

export async function accessToken(): Promise<string | null> {
  const auth = supabase()?.auth;
  if (!auth) return null;
  const { data } = await auth.getSession(); // refreshes an expired token by itself
  return data.session?.access_token ?? null;
}

export async function signInWithGoogle(): Promise<void> {
  await supabase()?.auth.signInWithOAuth({
    provider: "google",
    options: { redirectTo: window.location.origin },
  });
}

export async function signOut(): Promise<void> {
  await supabase()?.auth.signOut();
}

export function useSession(): { ready: boolean; session: Session | null } {
  const [state, setState] = useState<{ ready: boolean; session: Session | null }>({
    ready: !LOGIN_ON,
    session: null,
  });

  useEffect(() => {
    const auth = supabase()?.auth;
    if (!auth) return;
    void auth.getSession().then(({ data }) => setState({ ready: true, session: data.session }));
    const { data } = auth.onAuthStateChange((_event, session) => setState({ ready: true, session }));
    return () => data.subscription.unsubscribe();
  }, []);

  return state;
}
