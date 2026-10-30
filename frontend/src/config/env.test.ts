//frontend/src/config/env.test.ts
import { describe, expect, it } from 'vitest';
import { readEnv } from './env';

describe('readEnv', () => {
  it('trims slashes, defaults the URL and accepts only publishable keys', () => {
    expect(readEnv({ VITE_API_BASE_URL: 'http://x:8000///', VITE_CLERK_PUBLISHABLE_KEY: 'pk_test_abc' })).toEqual({
      apiBaseUrl: 'http://x:8000',
      clerkPublishableKey: 'pk_test_abc',
    });
    expect(readEnv({}).apiBaseUrl).toBe('http://127.0.0.1:8000');
    expect(readEnv({ VITE_CLERK_PUBLISHABLE_KEY: 'sk_test_secret' }).clerkPublishableKey).toBeUndefined();
  });
});
