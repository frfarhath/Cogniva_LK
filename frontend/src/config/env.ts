//frontend/src/config/env.ts
export interface AppEnv {
  apiBaseUrl: string;
  clerkPublishableKey: string | undefined;
}

export function normalizeBaseUrl(value: string | undefined): string {
  const fallback = 'http://127.0.0.1:8000';
  const raw = (value ?? '').trim() || fallback;
  return raw.replace(/\/+$/, '');
}

export function readEnv(source: Record<string, string | undefined> = import.meta.env): AppEnv {
  const key = (source.VITE_CLERK_PUBLISHABLE_KEY ?? '').trim();
  return {
    apiBaseUrl: normalizeBaseUrl(source.VITE_API_BASE_URL),
    clerkPublishableKey: /^pk_(test|live)_/.test(key) ? key : undefined,
  };
}

export const env: AppEnv = readEnv();
