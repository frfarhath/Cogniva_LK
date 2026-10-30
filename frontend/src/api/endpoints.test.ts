// frontend/src/api/endpoints.test.ts
import { describe, expect, it } from 'vitest';
import { createApiClient } from './client';
import { getReadiness } from './endpoints';

describe('getReadiness', () => {
  it('turns the 503 not_ready body back into a result', async () => {
    const body = { status: 'not_ready', checks: { database: 'failed', storage: 'ok' } };
    const api = createApiClient({
      baseUrl: 'http://api.test',
      fetchImpl: (async () => new Response(JSON.stringify(body), { status: 503 })) as unknown as typeof fetch,
    });
    await expect(getReadiness(api)).resolves.toEqual(body);
  });
});
